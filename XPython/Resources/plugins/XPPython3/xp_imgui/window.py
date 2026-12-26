##############################################
# To use:
# 1) create a draw callback which includes imgui code:
#      def drawCallback(windowID, refCon):
#          imgui.text('label')
#          if imgui.button("Press Me"):
#             do_something()
#
# 2) At some point (perhaps in response to menu selection)
#    Create an xp_imgui.Window() instance, passing in your drawCallback
#      imgWindow = Window([..., drawCallback, ...])
#      imgWindow.setTitle('<string>')
#
#    When the window is displayed, it will include imgui widgets
#
# 3) When you're done with the window, destroy it
#      ...
#      imgWindow.delete()
#
# Note that X-Plane has no "close box" callback, so if your window has a close box
#      which is clicked, X-Plane merely _hides_ the window.
#      We've added a new callback for imgWindow you can use, e.g.:
#          imgWindow.setOnClose(lambda win: win.delete())     # or save state, hide, ...
#      Use show / hide the window yourself with imgWindow.setVisible(True / False), not
#      xp.setWindowIsVisible(), so your own hiding is not mistaken for the user closing it.
#      (The implementation of this requires a FlightLoop which, essentially, checks to
#      see if the window _is_no_longer_visible_ & determines if no-longer-visible is
#      due to Laminar close window (i.e., "closed"), or your plugin merely
#      calling imgWindow.setVisible (i.e., "hidden")... If "closed", your onClose callback
#      is called.
#
# Once created, you will do your imgui drawing in your drawWindow callback
#   When you're called, we'll have already set up the environment:
#      set_current_context()
#      new_frame()
#      begin()
#        ... your callback here
#      end()
#      render()
# You callback will receive the XP windowID, and whatever you provided as
#   the reference constant
# You can set the window title using .setTitle(title=<string>)
#
# The imgui context, io/key-map setup, frame loop and keyboard translation all
# live in host.ImguiHost, which AvionicsDevice shares. THIS file is only the
# XPLMCreateWindowEx half: window geometry, window callbacks, window focus, and
# the boxel/native coordinate chain that the OpenGL renderer needs.
#
# YOU SHOULD NOT NEED TO MAKE ANY CHANGES TO THIS FILE -- if you do, it's most
# likely you're fixing a bug I should know about, so tell me about it -- support@xppython3.org

from types import ModuleType
from typing import Any, Optional, Self, Callable, Union
from collections import namedtuple
import sys
import time

from XPPython3 import xp
from XPPython3.xp_typing import XPLMWindowID, XPLMCursorStatus, XPLMFlightLoopID
from .host import ImguiHost, loge

CreateWindow_t = namedtuple('CreateWindow_t', ['left', 'top', 'right', 'bottom',
                                               'visible',
                                               'drawWindowFunc',
                                               'handleMouseClickFunc',
                                               'handleKeyFunc',
                                               'handleCursorFunc',
                                               'handleMouseWheelFunc',
                                               'refcon',
                                               'decorateAsFloatingWindow',
                                               'layer',
                                               'handleRightClickFunc',
                                               'contentType'])


# Close-box flight loops whose window was deleted from inside its own onClose callback: a
# flight loop is not destroyed from within its own callback, so it is destroyed on the next
# setOnClose() / delete() made from outside one.
_orphanLoops: list = []


_vr3dMouseRef: Any = None       # sim/graphics/VR/using_3d_mouse, found on first use (False: not found)


def _vrUsing3dMouse() -> bool:
    """X-Plane's VR 3D mouse cursor is on: VR pointing hovers like a desktop mouse (no laser wand)."""
    global _vr3dMouseRef
    if _vr3dMouseRef is None:
        _vr3dMouseRef = xp.findDataRef("sim/graphics/VR/using_3d_mouse") or False
    return bool(_vr3dMouseRef) and xp.getDatai(_vr3dMouseRef) != 0


def _reapOrphanLoops() -> None:
    while _orphanLoops:
        try:
            xp.destroyFlightLoop(_orphanLoops.pop())
        except Exception:  # pylint: disable=broad-except
            loge("Exception destroying a close-box flight loop")


class Window(ImguiHost):
    def __init__(self: Self, left: int = 100, top: int = 200, right: int = 200, bottom: int = 100, visible: int = 0,
                 draw: Optional[Callable] = None, refCon: Any = None, decoration: int = 1, layer: int = 1,
                 contentType: int = xp.WindowContentTypeOpenGL, binding: Union[str, ModuleType, None] = None,
                 defaultFontPath: Optional[str] = None, defaultFontSize: float = 16.0,
                 theme: Any = None, drawAfter: Optional[Callable] = None) -> None:
        self.createWindow_t = CreateWindow_t(left, top, right, bottom, visible, draw, None, None, None, None,
                                             refCon, decoration, layer, None, contentType)
        self.windowID: Optional[XPLMWindowID] = None
        self._onClose: Optional[Callable[["Window"], None]] = None
        self._closeLoop: Optional[XPLMFlightLoopID] = None         # flight loop watching for the close box, while _onClose is set
        self._hiddenByPlugin = not visible  # hidden through setVisible(False) (or created hidden): not a close
        self._inCloseCheck = False
        self.modelviewMatrixRef = xp.findDataRef("sim/graphics/view/modelview_matrix")
        self.viewportRef = xp.findDataRef("sim/graphics/view/viewport")
        self.projectionMatrixRef = xp.findDataRef("sim/graphics/view/projection_matrix")
        self.modelview: list[float] = []
        self.projection: list[float] = []
        self.viewport: list[int] = []

        # Set in imguiDrawWindow by call from xp.getWindowGeometry()
        self.mLeft = 0
        self.mRight = 0
        self.mTop = 0
        self.mBottom = 0

        # VR (see auditVrMouse()) and window moves (see imguiDrawWindow())
        self._wasInVR = False
        self._vrCursorActive = False
        self._vrIdleFrames = 0
        self._vrIdleSeconds = 0.0
        self._vrLastAudit: Optional[float] = None
        self._lastGeometry: Optional[tuple] = None
        self._movedAt = -1.0e9

        # Builds the imgui context and the renderer. Must run before createWindowEx:
        # the window can be drawn as soon as it exists.
        super().__init__(draw=draw, refCon=refCon, contentType=contentType, binding=binding,
                         defaultFontPath=defaultFontPath, defaultFontSize=defaultFontSize,
                         theme=theme, drawAfter=drawAfter)

        # Here, we create the XP window, but pass to it "our" callbacks (e.g., self.drawWindow, self.handleMouseClick)
        # "Our" callbacks will do whatever they need to do and then call the user-provided callbacks
        self.windowID = xp.createWindowEx(
            self.createWindow_t.left, self.createWindow_t.top, self.createWindow_t.right, self.createWindow_t.bottom,
            self.createWindow_t.visible,
            self.imguiDrawWindow, self.imguiHandleMouseClick, self.imguiHandleKey,
            self.imguiHandleCursor, self.imguiHandleMouseWheel, self.createWindow_t.refcon,
            self.createWindow_t.decorateAsFloatingWindow, self.createWindow_t.layer,
            self.imguiHandleRightClick,
            contentType=self.createWindow_t.contentType)
        xp.bringWindowToFront(self.windowID)

    def delete(self: Self) -> None:
        self.stop = True
        self._onClose = None
        self._dropCloseLoop()
        if not self._inCloseCheck:
            _reapOrphanLoops()
        try:
            self.deleteHost()          # renderer + imgui context, in that order
            if self.windowID is not None:
                xp.destroyWindow(self.windowID)
                self.windowID = None
        except Exception:  # pylint: disable=broad-except
            loge("Exception while trying to delete window")

    def setTitle(self: Self, title: str) -> None:
        if self.windowID is not None:
            xp.setWindowTitle(self.windowID, title)

    # ---- visibility and the close box ----------------------------------------

    def setVisible(self: Self, visible: bool = True) -> None:
        """Show or hide the window. Use this rather than xp.setWindowIsVisible(): a window
        hidden here is not reported to the setOnClose() callback."""
        self._hiddenByPlugin = not visible
        if self.windowID is not None:
            xp.setWindowIsVisible(self.windowID, 1 if visible else 0)

    def isVisible(self: Self) -> bool:
        return self.windowID is not None and bool(xp.getWindowIsVisible(self.windowID))

    def setOnClose(self: Self, fn: Optional[Callable[["Window"], None]]) -> None:
        """Call fn(window) when the user closes the window with its close box (None: stop).

        X-Plane has no close-box callback: the click only hides the window. So, as FlyWithLua's
        float_wnd_set_onclose does, a flight loop checks each frame whether the window has
        become hidden without the plugin hiding it (see setVisible()). fn decides what closing
        means: delete() the window, keep it for later (setVisible(True) brings it back, and a
        later close is reported again), save its position, ... Nothing else happens on close."""
        self._onClose = fn
        if not self._inCloseCheck:
            _reapOrphanLoops()
        if fn is None:
            self._dropCloseLoop()
            return
        if self._closeLoop is None:
            self._closeLoop = xp.createFlightLoop(self._closeLoopCallback)
        xp.scheduleFlightLoop(self._closeLoop, -1)          # every flight loop

    def _closeLoopCallback(self: Self, _since: float, _elapsed: float, _counter: int, _refCon: Any) -> float:
        if self._onClose is None or self.windowID is None:
            return 0                                       # stop
        if xp.getWindowIsVisible(self.windowID):
            self._hiddenByPlugin = False                   # shown again (by anyone): a later hide may be a close
            return -1
        if self._hiddenByPlugin:
            return -1
        self._hiddenByPlugin = True                        # report this close once
        fn = self._onClose
        self._inCloseCheck = True
        try:
            fn(self)
        except Exception:  # pylint: disable=broad-except
            loge("Exception in the window's onClose callback")
        finally:
            self._inCloseCheck = False
        return -1 if (self._onClose is not None and self.windowID is not None) else 0

    def _dropCloseLoop(self: Self) -> None:
        if self._closeLoop is None:
            return
        if self._inCloseCheck:
            # Called from the onClose callback itself (e.g. it delete()s the window): the loop
            # stops by returning 0, and is destroyed later, from outside its own callback.
            _orphanLoops.append(self._closeLoop)
            self._closeLoop = None
            return
        _reapOrphanLoops()
        try:
            xp.destroyFlightLoop(self._closeLoop)
        except Exception:  # pylint: disable=broad-except
            loge("Exception destroying the close-box flight loop")
        self._closeLoop = None

    # ---- ImguiHost hooks -----------------------------------------------------

    def displaySize(self: Self) -> tuple[float, float]:
        sx, sy = self.contentScale              # ImGui lays out in unscaled pixels (see setContentScale())
        return (self.mRight - self.mLeft) / sx, (self.mTop - self.mBottom) / sy

    def setContentScale(self: Self, sx: float = 1.0, sy: Optional[float] = None) -> None:
        """Scale everything ImGui draws by (sx, sy) -- sy defaults to sx: ImGui then lays out in a window of
        (width / sx, height / sy) pixels, and its output is stretched to fill the real one, mouse included.
        E.g. (w / W, h / H) keeps the content of a W x H window however the window is resized. (1, 1),
        the default, is no scaling. Applies from the next frame."""
        sy = sx if sy is None else sy
        if sx <= 0 or sy <= 0:
            raise ValueError(f"content scale must be positive, not ({sx}, {sy})")
        self.contentScale = (float(sx), float(sy))

    def getContentScale(self: Self) -> tuple[float, float]:
        return self.contentScale

    def panelOrigin(self: Self) -> tuple[float, float]:
        # mLeft / mTop are refreshed from xp.getWindowGeometry() in imguiDrawWindow,
        # immediately before drawFrame() -> renderer.render().
        return float(self.mLeft), float(self.mTop)

    def callUserDraw(self: Self) -> None:
        if self.createWindow_t.drawWindowFunc:
            self.createWindow_t.drawWindowFunc(self.windowID, self.createWindow_t.refcon)

    def hasInputFocus(self: Self) -> bool:
        if self.windowID is None:
            return False
        return bool(xp.hasKeyboardFocus(self.windowID))

    def requestInputFocus(self: Self, req: bool) -> None:
        if self.windowID is not None:
            xp.takeKeyboardFocus(self.windowID if req else 0)

    def isFrontmost(self: Self) -> bool:
        return self.windowID is not None and bool(xp.isWindowInFront(self.windowID))

    # ---- X-Plane window callbacks -------------------------------------------

    def imguiDrawWindow(self: Self, windowID: XPLMWindowID, _inRefCon: Any) -> None:
        # updateMatrices + geometry FIRST: the OpenGL renderer reads both, and
        # displaySize()/translateToImguiSpace() are built from the geometry.
        self.updateMatrices()
        geom = xp.getWindowGeometry(windowID)
        if geom is not None:
            (self.mLeft, self.mTop, self.mRight, self.mBottom) = geom
        inVR = bool(xp.windowIsInVR(windowID))
        if inVR != self._wasInVR:                    # into or out of VR: forget where the pointer was
            self._wasInVR = inVR
            self._resetVrWatchdog(False)
            self.invalidateMouse()
        if inVR:
            self.auditVrMouse()
        elif self.useCursors:
            self.auditMouse()
        # For ImGee's host callbacks (host.drawingHost()): a laser wand cannot hover; a moved window must not
        # show tooltips -- X-Plane moves it with the mouse, so the pointer stays still over one widget.
        self.vrWand = inVR and not _vrUsing3dMouse()
        now = time.perf_counter()
        if geom is not None and self._lastGeometry is not None and geom != self._lastGeometry and not inVR:
            self._movedAt = now
        self._lastGeometry = geom
        self.windowMoving = now - self._movedAt < self.MOVE_HOLD_SECONDS
        self.drawFrame()

    def imguiHandleMouseClick(self: Self, _inWindowID: int, x: int, y: int, inMouse: int, _inRefCon: Any) -> int:
        imguiX, imguiY = self.translateToImguiSpace(x, y)
        self.setMouse(imguiX, imguiY, down=inMouse in (xp.MouseDown, xp.MouseDrag))
        # Return 1 to indicate we've handled the mouse click
        return 1

    def imguiHandleRightClick(self: Self, _inWindowID: XPLMWindowID, _x, _y, _inMouse, _inRefCon) -> int:
        return 1

    def imguiHandleCursor(self: Self, _inWindowID: XPLMWindowID, x: int, y: int, _inRefCon: Any) -> XPLMCursorStatus:
        """Hover tracking. Fires while the cursor is over the window with no button
        down, which is what imgui needs for hover states -- previously this returned
        without touching io, so mouse_pos only ever updated on a click."""
        imguiX, imguiY = self.translateToImguiSpace(x, y)
        self.setMouse(imguiX, imguiY)
        if not self.useCursors:
            return xp.CursorDefault
        if imguiX == -sys.float_info.max or self.inResizeBand(x, y):
            # Outside our content, or on X-Plane's own resize border: X-Plane's cursor
            # (which may be a resize arrow) applies, and ImGui must not draw one too.
            self.invalidateMouse()
            return xp.CursorDefault
        return self.cursorStatus()

    def imguiHandleMouseWheel(self: Self, _inWindowID: XPLMWindowID, x: int, y: int,
                              wheel: int, clicks: int, _inRefCon: Any) -> int:
        """Feed the wheel to imgui so scrollable regions work -- previously the
        wheel value was discarded and io.mouse_wheel was never set."""
        imguiX, imguiY = self.translateToImguiSpace(x, y)
        self.setMouse(imguiX, imguiY)
        self.addWheel(wheel, clicks)
        return 1

    def imguiHandleKey(self: Self, _inWindowID: XPLMWindowID, inKey: int, inFlags: int, inVirtualKey: int,
                       _inRefCon: Any, losingFocus: int) -> None:
        self.handleKey(inKey, inFlags, inVirtualKey, losingFocus)

    # ---- cursors -------------------------------------------------------------

    # Border widths (boxels) X-Plane keeps for resizing a SelfDecoratedResizable window.
    RESIZE_LEFT, RESIZE_TOP, RESIZE_RIGHT, RESIZE_BOTTOM = 15, 5, 15, 15

    def inResizeBand(self: Self, x: float, y: float) -> bool:
        """Is global point (x, y) on X-Plane's resize border of this window? Only windows
        that are SelfDecoratedResizable, inside the sim (not popped out or in VR), have one."""
        if self.createWindow_t.decorateAsFloatingWindow != xp.WindowDecorationSelfDecoratedResizable \
                or self.windowID is None:
            return False
        if xp.windowIsPoppedOut(self.windowID) or xp.windowIsInVR(self.windowID):
            return False
        return (x < self.mLeft + self.RESIZE_LEFT or x > self.mRight - self.RESIZE_RIGHT
                or y > self.mTop - self.RESIZE_TOP or y < self.mBottom + self.RESIZE_BOTTOM)

    # A VR pointer leaves no trace when it stops: X-Plane calls the cursor callback while a VR controller's
    # ray is on the window, and a laser wand's ray only while clicking. With no input for this long (and no
    # button down), the pointer is gone: tell ImGui. (A VR 3D mouse streams positions while it hovers.)
    VR_IDLE_FRAMES, VR_IDLE_SECONDS = 3, 0.08
    # After the window's position or size last changed, it counts as moving this long (tooltips stay hidden).
    MOVE_HOLD_SECONDS = 0.25

    def _resetVrWatchdog(self: Self, active: bool) -> None:
        self._vrCursorActive = active
        self._vrIdleFrames = 0
        self._vrIdleSeconds = 0.0

    def auditVrMouse(self: Self) -> None:
        """Each frame in VR: the VR counterpart of auditMouse() (which cannot work there: the global mouse
        location is the desktop's). See VR_IDLE_FRAMES."""
        now = time.perf_counter()
        dt = now - self._vrLastAudit if self._vrLastAudit is not None else 0.0
        self._vrLastAudit = now
        if self._mouseDown or self._mouseInput:
            self._mouseInput = False
            self._resetVrWatchdog(True)
            return
        if not self._vrCursorActive:
            return
        self._vrIdleFrames += 1
        self._vrIdleSeconds += min(dt, 0.25)
        if self._vrIdleFrames >= self.VR_IDLE_FRAMES and self._vrIdleSeconds >= self.VR_IDLE_SECONDS:
            self._resetVrWatchdog(False)
            self.invalidateMouse()

    def auditMouse(self: Self) -> None:
        """Each frame: if the mouse has left our content, tell ImGui. X-Plane stops calling
        the cursor callback once the mouse is outside, which would leave a phantom cursor
        and a stuck hover. Skipped while a button is held, so drags can leave the window."""
        if self._mouseDown or self.windowID is None or xp.windowIsInVR(self.windowID):
            return
        loc = xp.getMouseLocationGlobal()
        if loc is None:
            return
        x, y = loc
        inside = self.mLeft <= x <= self.mRight and self.mBottom <= y <= self.mTop
        if not inside or self.inResizeBand(x, y):
            self.invalidateMouse()

    # ---- coordinates ---------------------------------------------------------

    def translateToImguiSpace(self: Self, x: float, y: float) -> tuple[float, float]:
        imguiX = x - self.mLeft
        if imguiX < 0 or imguiX > (self.mRight - self.mLeft):
            return -sys.float_info.max, -sys.float_info.max
        imguiY = self.mTop - y
        if imguiY < 0 or imguiY > (self.mTop - self.mBottom):
            return -sys.float_info.max, -sys.float_info.max
        sx, sy = self.contentScale
        return imguiX / sx, imguiY / sy

    def translateImguiToBoxel(self: Self, x: float, y: float) -> tuple[int, int]:
        sx, sy = self.contentScale
        return int(self.mLeft + x * sx), int(self.mTop - y * sy)

    def boxelsToNative(self: Self, x: float, y: float) -> tuple[int, int]:
        # vrEnabledRef = XPLMFindDataRef("sim/graphics/VR/enabled");
        try:
            boxelPos = (float(x), float(y), 0, 1)

            eye = self.multMatrixVec4f(self.modelview, boxelPos)
            ndc = self.multMatrixVec4f(self.projection, eye)
            outX = int((ndc[0] * 0.5 + 0.5) * self.viewport[2] + self.viewport[0])
            outY = int((ndc[1] * 0.5 + 0.5) * self.viewport[3] + self.viewport[1])
        except Exception as e:  # pylint: disable=broad-except
            xp.log(f"Exception in Boxesl to Native: {e}")
            raise
        return outX, outY

    @staticmethod
    def multMatrixVec4f(m: list[float], v: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
        return (v[0] * m[0] + v[1] * m[4] + v[2] * m[8] + v[3] * m[12],
                v[0] * m[1] + v[1] * m[5] + v[2] * m[9] + v[3] * m[13],
                v[0] * m[2] + v[1] * m[6] + v[2] * m[10] + v[3] * m[14],
                v[0] * m[3] + v[1] * m[7] + v[2] * m[11] + v[3] * m[15])

    def updateMatrices(self: Self) -> None:
        xp.getDatavf(self.modelviewMatrixRef, self.modelview, 0, 16)
        xp.getDatavf(self.projectionMatrixRef, self.projection, 0, 16)
        xp.getDatavi(self.viewportRef, self.viewport, 0, 4)
