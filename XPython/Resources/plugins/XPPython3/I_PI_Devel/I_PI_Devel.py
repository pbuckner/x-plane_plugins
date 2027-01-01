"""I_PI_Devel -- XPPython3 development tools, in xp_imgui windows (imgui-bundle's ImGui + imgee):

  * Console: a Python interpreter running inside X-Plane -- test code, and run commands to get or
    change the sim's current state (history, completion, signature hints, a multi-line editor,
    SDK / dataref / command search ...). See devel/console.py.
  * ImGui Canvas: draw in an xp_imgui window, live -- a Python editor whose draw() runs in a second
    window, which updates as you edit. See devel/imgui_canvas.py (and devel/canvas.py, shared).
  * Panel Canvas: the same, drawing with X-Plane's panel graphics (XPLMPanelGraphics) in a panel
    graphics window. See devel/panel_canvas.py.
  * OpenGL Canvas: the same, drawing with OpenGL (PyOpenGL, XPPython3's xpgl) in an OpenGL window.
    See devel/opengl_canvas.py.

XPPython3 > Devel (a submenu of XPPython3's own menu) has a menu item for each, and each has a toggle command:
    XPPython3/devel/console        Console
    XPPython3/devel/imgui_canvas   ImGui Canvas (editor and display windows)
    XPPython3/devel/panel_canvas   Panel Canvas (editor and display windows)
    XPPython3/devel/opengl_canvas  OpenGL Canvas (editor and display windows)

Layout: an XPPython3 internal plugin -- XPPython3 loads XPPython3/I_PI_Devel/I_PI_Devel.py (as
XPPython3.I_PI_Devel.I_PI_Devel); the rest is in the devel/ package beside it, imported relatively. Only
I_PI_*.py files are loaded as plugins, so nothing in devel/ is.

The Devel submenu is added to XPPython3's menu (made by I_PI_Updater, which publishes it as
I_PI_Updater.XPPython3_Menu) in XPluginEnable -- every plugin's XPluginStart has run by then -- and
removed in XPluginDisable. Without that menu (I_PI_Updater not loaded), it goes in the Plugins menu,
as "XPPython3 Devel".

The windows open at the start are the ones open when the plugin last stopped (remembered in
Output/preferences/xppython3_devel.json): perhaps none, perhaps all; the first time, the Console.

This file is the only X-Plane-specific part: commands, menus, windows and the flight loop. The window
contents (Console, the canvases) also run without X-Plane:
    XPPython3/tools/standalone.py console
    XPPython3/tools/standalone.py imgui-canvas
    XPPython3/tools/standalone.py panel-canvas
    XPPython3/tools/standalone.py opengl-canvas
"""
from __future__ import annotations    # (annotations name things that are missing without imgui: see load())

import importlib
import json
import os
import sys
import traceback
from typing import Any, Callable, List, Optional, Union

from XPPython3 import xp, xp_imgui
from XPPython3.updater.message import MessageWindow
from XPPython3.utils import xp_pip
from XPPython3.xp_typing import XPLMCommandRef, XPLMFlightLoopID, XPLMMenuID, XPLMWindowID

TAG = '[Devel]'
Prefs_Filename = 'xppython3_devel.json'   # which windows were open when the plugin last stopped
FIRST_RUN_WINDOWS = ['console']           # ... and, with no such file yet, these
MENU_NAME = 'Devel'                       # in XPPython3's menu ...
FALLBACK_MENU_NAME = 'XPPython3 Devel'    # ... or, without it, in the Plugins menu
CONSOLE_COMMAND = 'XPPython3/devel/console'
IMGUI_CANVAS_COMMAND = 'XPPython3/devel/imgui_canvas'
PANEL_CANVAS_COMMAND = 'XPPython3/devel/panel_canvas'
OPENGL_CANVAS_COMMAND = 'XPPython3/devel/opengl_canvas'

# Panel graphics is what xp_imgui recommends; switch to xp.WindowContentTypeOpenGL if needed.
CONTENT_TYPE = xp.WindowContentTypePanelGraphics

# Where a canvas's windows open: the editor's top this far below the top of the screen (60 from its left), and
# the display overlapping its top-right corner -- its top this far above the editor's, its right edge this far
# right of the editor's (both kept on the screen).
EDITOR_TOP_GAP = 150
DISPLAY_OFFSET = 80


def load() -> bool:
    """Import imgui, imgee and, with them, the Console and the canvases: False if they are not installed (yet). They
    are not the first time X-Plane runs with a new XPPython3, when I_PI_FirstTime is still installing them, so this
    is called at the start and, if need be, again each time one of the windows is asked for."""
    global imgee, SharedTheme, canvas, console, Canvas, Console, ImguiCanvas, OpenGLCanvas, PanelCanvas, MISSING
    if MISSING is None:
        return True
    if xp_pip.isRunning():
        MISSING = 'packages are being installed'      # (perhaps half of them: do not import any now)
        return False
    importlib.invalidate_caches()                     # (they may have been installed since X-Plane started)
    try:
        import imgee
        from imgee.themes import SharedTheme
        from .devel import canvas, console
        from .devel.canvas import Canvas
        from .devel.console import Console
        from .devel.imgui_canvas import ImguiCanvas
        from .devel.opengl_canvas import OpenGLCanvas
        from .devel.panel_canvas import PanelCanvas
    except ImportError as e:
        MISSING = str(e)
        return False
    MISSING = None
    return True


MISSING: Optional[str] = 'not loaded yet'             # why load() is False

# Window size limits (boxels): no real maximum, so a window -- popped out especially -- can be as large as any
# monitor. (X-Plane's screen bounds are only its main window's; nor does the SDK say what a window's default
# limits are, so every window here sets them.) MIN_SIZE: Canvas's windows (the Console has its own).
MAX_SIZE = 32767
MIN_SIZE = (200, 120)


# Close-watching flight loops of DrawWindows deleted from inside their own onClose (a flight loop can't destroy
# itself): destroyed later, by reapLoops(), from outside any of them.
ORPHAN_LOOPS: List[XPLMFlightLoopID] = []


def reapLoops() -> None:
    while ORPHAN_LOOPS:
        try:
            xp.destroyFlightLoop(ORPHAN_LOOPS.pop())
        except Exception:  # pylint: disable=broad-except
            pass


class DrawWindow:
    """A plain X-Plane window -- content type panel graphics (Panel Canvas's display) or OpenGL (OpenGL Canvas's):
    draw(windowID, refCon) is its draw callback. As xp_imgui.Window, it has setTitle(), setOnClose() and delete():
    X-Plane has no close-box callback (the click only hides the window), so a flight loop watches for that."""

    def __init__(self, draw: Callable, title: str, left: int, top: int, right: int, bottom: int,
                 contentType: int) -> None:
        self.windowID: Optional[XPLMWindowID] = xp.createWindowEx([
            left, top, right, bottom, 1, draw,
            None, None, None, None,          # mouse click, key, cursor, wheel: none (the code only draws)
            None,                            # refCon
            xp.WindowDecorationRoundRectangle, xp.WindowLayerFloatingWindows,
            None,                            # right click
            contentType, None, None])
        xp.setWindowPositioningMode(self.windowID, xp.WindowPositionFree, -1)
        xp.setWindowResizingLimits(self.windowID, *MIN_SIZE, MAX_SIZE, MAX_SIZE)
        xp.setWindowTitle(self.windowID, title)
        self.onClose: Optional[Callable[["DrawWindow"], None]] = None
        self.closeLoop: Optional[XPLMFlightLoopID] = None
        self.inCloseLoop = False
        reapLoops()

    def setTitle(self, title: str) -> None:
        if self.windowID is not None:
            xp.setWindowTitle(self.windowID, title)

    def setOnClose(self, fn: Optional[Callable[["DrawWindow"], None]]) -> None:
        self.onClose = fn
        if fn is not None and self.closeLoop is None:
            self.closeLoop = xp.createFlightLoop(self.closeLoopCallback)
            xp.scheduleFlightLoop(self.closeLoop, -1)

    def closeLoopCallback(self, _since: float, _elapsed: float, _counter: int, _refCon: Any) -> float:
        if self.windowID is None or self.onClose is None:
            return 0
        if xp.getWindowIsVisible(self.windowID):
            return -1                        # every flight loop
        fn, self.onClose = self.onClose, None    # closed (hidden by its close box): report it, once
        self.inCloseLoop = True
        try:
            fn(self)
        except Exception:  # pylint: disable=broad-except
            xp.log(f"{TAG} exception in a window's onClose\n{traceback.format_exc()}")
        finally:
            self.inCloseLoop = False
        return 0

    def delete(self) -> None:
        if self.closeLoop is not None:
            if self.inCloseLoop:             # (from its onClose: the loop stops -- 0 returned -- and goes later)
                ORPHAN_LOOPS.append(self.closeLoop)
            else:
                try:
                    xp.destroyFlightLoop(self.closeLoop)
                except Exception:  # pylint: disable=broad-except
                    pass
            self.closeLoop = None
        if self.windowID is not None:
            xp.destroyWindow(self.windowID)
            self.windowID = None


class CanvasManager:
    """One canvas (ImguiCanvas, PanelCanvas or OpenGLCanvas): its toggle command, its editor window (an xp_imgui
    window) and its display window: an xp_imgui window (displayType None), or a DrawWindow of that content type."""

    def __init__(self, name: str, clsName: str, offset: int, displayType: Optional[int],
                 ready: Callable[[], bool]) -> None:
        """clsName: in this module, once load() is True. ready(): that, telling the user if it is not."""
        self.name = name                     # in the remembered window list: name (editor), name + '_display'
        self.clsName = clsName
        self.ready = ready
        self.offset = offset                 # (the canvases' windows open a little apart)
        self.displayType = displayType
        self.theme: Optional[SharedTheme] = None   # (each canvas has its own theme: it remembers it)
        self.canvas: Optional[Canvas] = None
        self.editorWin: Optional[xp_imgui.Window] = None
        self.displayWin: Any = None
        self.editorHome: Optional[tuple[int, int, int, int]] = None   # where the editor opened (left, top, right, bottom)

    def command(self, _cmd: XPLMCommandRef, phase: int, _ref: Any) -> int:
        if phase == xp.CommandBegin:
            if self.editorWin is not None:
                self.close()
            elif self.ready():
                self.open()
        return 1

    @property
    def cls(self) -> type:
        return globals()[self.clsName]

    def imguiWindow(self, draw: Callable, title: str, left: int, top: int, w: int, h: int,
                    onClose: Callable[[], None]) -> xp_imgui.Window:
        win = xp_imgui.Window(left=left, top=top, right=left + w, bottom=top - h, visible=1, draw=draw,
                              contentType=CONTENT_TYPE, binding='bundle', theme=self.theme)
        win.setTitle(title)
        win.setOnClose(lambda _win: onClose())
        xp.setWindowResizingLimits(win.windowID, *MIN_SIZE, MAX_SIZE, MAX_SIZE)
        return win

    def openWindows(self) -> List[str]:
        """Which of its windows are open, by name (for the remembered window list)."""
        return ([self.name] if self.editorWin is not None else []) \
            + ([self.name + '_display'] if self.displayWin is not None else [])

    def open(self, display: bool = True) -> None:
        """The editor and (display) the display window."""
        tag = self.cls.TAG
        try:
            self.theme = self.theme or SharedTheme()
            self.canvas = self.cls(self.openDisplay, self.theme)
            _sw, sh = xp.getScreenSize()
            left, top = 60 + self.offset, sh - EDITOR_TOP_GAP - self.offset
            self.editorHome = (left, top, left + canvas.EDITOR_W, top - canvas.EDITOR_H)
            self.editorWin = self.imguiWindow(self.canvas.draw, f'{self.cls.NAME} Editor', left, top,
                                              canvas.EDITOR_W, canvas.EDITOR_H, self.close)
            self.editorWin.setScrolling(False)               # the editor and output pane scroll themselves
            self.canvas.win = self.editorWin
            if display:
                self.openDisplay()
            xp.log(f"{tag} opened (ImGee {imgee.IMGEE_VERSION}); sketches in {self.canvas.sketch_dir()}")
        except Exception:  # pylint: disable=broad-except
            xp.log(f"{tag} FAILED to open\n{traceback.format_exc()}")

    def openWith(self, code: str, name: str) -> None:
        """The editor and display windows, opened or brought to the front, with this code. (Not from inside another
        window's ImGui frame: opening runs the last sketch's enable().)"""
        if self.editorWin is None:
            self.open()
        elif self.editorWin.windowID is not None:
            xp.bringWindowToFront(self.editorWin.windowID)
        self.openDisplay()
        if self.canvas is not None:
            self.canvas.load(code, name)

    def openDisplay(self) -> None:
        if self.canvas is None:
            return
        if self.displayWin is not None:
            if self.displayWin.windowID is not None:
                xp.bringWindowToFront(self.displayWin.windowID)
            return
        try:
            sw, sh = xp.getScreenSize()
            w, h = self.canvas.display_size_wanted()           # the code's WIDTH, HEIGHT (else the default)
            _edLeft, edTop, edRight, _edBottom = self.editorPlace()
            right = min(edRight + DISPLAY_OFFSET, sw - 10)       # over the editor's top-right corner (on the screen)
            top = min(edTop + DISPLAY_OFFSET, sh - 10)
            left = max(10, right - w)
            if self.displayType is None:
                self.displayWin = self.imguiWindow(self.canvas.display_draw, self.canvas.title(), left, top,
                                                   w, h, self.closeDisplay)
            else:
                self.displayWin = DrawWindow(self.canvas.display_draw, self.canvas.title(), left, top,
                                             left + w, top - h, self.displayType)
                self.displayWin.setOnClose(lambda _win: self.closeDisplay())
            self.canvas.display_win = self.displayWin
        except Exception:  # pylint: disable=broad-except
            xp.log(f"{self.cls.TAG} FAILED to open the display window\n{traceback.format_exc()}")

    def editorPlace(self) -> tuple[int, int, int, int]:
        """The editor's (left, top, right, bottom), in X-Plane's coordinates: where it is now -- or, popped out
        (its geometry then the OS window's), where it opened."""
        wid = self.editorWin.windowID if self.editorWin is not None else None
        if wid is not None and not xp.windowIsPoppedOut(wid):
            geometry = xp.getWindowGeometry(wid)
            if geometry:
                return geometry
        if self.editorHome is not None:
            return self.editorHome
        _sw, sh = xp.getScreenSize()
        left, top = 60 + self.offset, sh - EDITOR_TOP_GAP - self.offset
        return left, top, left + canvas.EDITOR_W, top - canvas.EDITOR_H

    def closeDisplay(self) -> None:
        if self.displayWin is not None:
            self.displayWin.delete()
            self.displayWin = None
        if self.canvas is not None:
            self.canvas.display_closed()

    def close(self) -> None:
        self.closeDisplay()
        reapLoops()
        if self.editorWin is not None:
            self.editorWin.delete()
            self.editorWin = None
        if self.canvas is not None:
            self.canvas.cleanup()
            self.canvas = None


class PythonInterface:
    def __init__(self) -> None:
        self.menuParent: Optional[XPLMMenuID] = None   # XPPython3's menu (or the Plugins menu) ...
        self.menuIdx: Optional[int] = None         # ... our item in it ...
        self.menuSeparator = False                 # ... after a separator (XPPython3's menu) ...
        self.menuID: Optional[XPLMMenuID] = None   # ... and our submenu
        self.menuItems: List[tuple[str, XPLMCommandRef]] = []   # its items: (label, command)
        self.commands: List[tuple[XPLMCommandRef, Callable]] = []   # (command, handler), to unregister

        # Console
        self.console: Optional[Console] = None
        self.consoleWin: Optional[xp_imgui.Window] = None
        self.consoleGeometry: Optional[tuple[int, int, int, int]] = None   # where it last was, docked
        self.deferLoop: XPLMFlightLoopID = None
        self.inDeferLoop = False
        # Console actions, and openInImguiCanvas()'s, run from a flight loop, outside the frame
        self.pending: List[Union[str, Callable[[], None]]] = []

        # the canvases
        self.imguiCanvas = CanvasManager('imgui_canvas', 'ImguiCanvas', 0, None, self.ready)
        self.panelCanvas = CanvasManager('panel_canvas', 'PanelCanvas', 40, xp.WindowContentTypePanelGraphics,
                                         self.ready)
        self.openglCanvas = CanvasManager('opengl_canvas', 'OpenGLCanvas', 80, xp.WindowContentTypeOpenGL, self.ready)
        self.message: Optional[MessageWindow] = None      # see ready()

    # ---- plugin ---------------------------------------------------------------------

    def XPluginStart(self) -> tuple[str, str, str]:
        try:
            consoleCmd = self.addCommand(CONSOLE_COMMAND, 'Toggle the Console (Python interpreter) window',
                                         self.consoleCommand)
            imguiCmd = self.addCommand(IMGUI_CANVAS_COMMAND, 'Toggle the ImGui Canvas editor and display windows',
                                       self.imguiCanvas.command)
            panelCmd = self.addCommand(PANEL_CANVAS_COMMAND, 'Toggle the Panel Canvas editor and display windows',
                                       self.panelCanvas.command)
            openglCmd = self.addCommand(OPENGL_CANVAS_COMMAND, 'Toggle the OpenGL Canvas editor and display windows',
                                        self.openglCanvas.command)
            self.menuItems = [('Console', consoleCmd), ('ImGui Canvas', imguiCmd), ('Panel Canvas', panelCmd),
                              ('OpenGL Canvas', openglCmd)]      # (the menu itself: XPluginEnable)
        except Exception:  # pylint: disable=broad-except
            xp.log(f"{TAG} could not create the commands\n{traceback.format_exc()}")
        return ('XPPython3 Devel', 'xppython3.devel',
                'Development tools: Console (Python interpreter); ImGui, Panel and OpenGL Canvases (live drawing)')

    def XPluginEnable(self) -> int:
        self.addMenu()
        self.deferLoop = xp.createFlightLoop(self.deferredCallback)
        if load():
            self.startConsole()
            self.openWindows(self.loadOpenWindows())   # the windows open when the plugin last stopped
        else:
            # Most likely they are being installed: the user is told if they ask for a window before then
            xp.log(f"{TAG} Console and Canvas are not available yet, imgui / imgee cannot be imported: {MISSING}")
        return 1

    def startConsole(self) -> None:
        if self.console is None:
            self.console = Console(self.requestConsole)
            self.console.start()

    def ready(self) -> bool:
        """Whether the windows can be opened -- imgui and imgee may have been installed since X-Plane started --,
        and if not, a message."""
        if self.deferLoop is None:                # (disabled)
            return False
        if load():
            if self.message is not None and self.message.isOpen():
                self.message.dismiss()
            self.startConsole()
            return True
        xp.log(f"{TAG} Console and Canvas are not available, imgui / imgee cannot be imported: {MISSING}")
        firstTime = sys.modules.get('XPPython3.I_PI_FirstTime')
        heading = 'Not Available'
        if xp_pip.isRunning():
            heading = 'Not Available Yet'
            text = ("They need Python packages which are being installed now.\n\n"
                    "Let the \"PIP Output\" window complete, then try again.")
        elif firstTime is not None and not firstTime.has_imgee_wheel():
            text = ("They need the Python package imgee, which is not available for this computer:\n"
                    "see XPPython3Log.txt.")
        else:
            text = ("They need the Python packages imgui-bundle and imgee, which are not installed.\n\n"
                    "XPPython3 installs them when X-Plane starts: check your Internet connection, and restart "
                    "X-Plane.\nIf this message returns after that, see XPPython3Log.txt.")
        try:
            if self.message is not None and self.message.isOpen():
                self.message.HEADING, self.message.text = heading, text
                xp.bringWindowToFront(self.message.win.windowID)
            else:
                self.message = MessageWindow('XPPython3 Devel', heading, 'Console and Canvas', text, lines=5)
                self.message.open()
        except Exception:  # pylint: disable=broad-except
            xp.log(f"{TAG} could not show the message\n{traceback.format_exc()}")
        return False

    def canvases(self) -> List[CanvasManager]:
        return [self.imguiCanvas, self.panelCanvas, self.openglCanvas]

    # ---- which windows were open, remembered -------------------------------------------

    @staticmethod
    def prefsPath() -> str:
        """In X-Plane's preferences folder. $DEVEL_DIR overrides it (test runs: not the sim's)."""
        return os.path.join(os.environ.get('DEVEL_DIR') or os.path.dirname(xp.getPrefsPath()), Prefs_Filename)

    def loadOpenWindows(self) -> List[str]:
        try:
            with open(self.prefsPath(), encoding='utf-8') as fp:
                names = json.load(fp).get('open', [])
            return [str(n) for n in names] if isinstance(names, list) else []
        except (OSError, ValueError, AttributeError):
            return list(FIRST_RUN_WINDOWS)    # (no file: the first time)

    def saveOpenWindows(self) -> None:
        names = (['console'] if self.consoleWin is not None else []) \
            + [n for c in self.canvases() for n in c.openWindows()]
        try:
            with open(self.prefsPath(), 'w', encoding='utf-8') as fp:
                json.dump({'open': names}, fp)
        except OSError as e:
            xp.log(f"{TAG} could not save which windows are open: {e}")

    def openWindows(self, names: List[str]) -> None:
        if 'console' in names:
            self.openConsole()
        for c in self.canvases():
            if c.name in names:
                c.open(display=c.name + '_display' in names)

    def XPluginDisable(self) -> None:
        self.removeMenu()
        if MISSING is None:                   # (else none could be open: keep what was remembered)
            self.saveOpenWindows()            # (before they close: which were open at the end)
        self.imguiCanvas.close()
        self.panelCanvas.close()
        self.openglCanvas.close()
        self.closeConsole()
        if self.message is not None:
            self.message.close()
            self.message = None
        if self.deferLoop is not None:
            if self.inDeferLoop:
                # e.g., ^R: reload was started from our own flight loop, which can't destroy itself.
                xp.log(f"{TAG} disabled from within deferred flight loop; leaving it to XPPython3 to clean up")
            else:
                xp.destroyFlightLoop(self.deferLoop)
            self.deferLoop = None

    def XPluginStop(self) -> None:
        self.imguiCanvas.close()
        self.panelCanvas.close()
        self.openglCanvas.close()
        self.closeConsole()
        try:
            for cmd, handler in self.commands:
                xp.unregisterCommandHandler(cmd, handler, 1, None)
            self.commands = []
        except Exception:  # pylint: disable=broad-except
            xp.log(f"{TAG} could not remove the commands\n{traceback.format_exc()}")
        self.removeMenu()                     # (if still there)

    # ---- the Devel menu ---------------------------------------------------------------

    @staticmethod
    def xppython3Menu() -> Optional[XPLMMenuID]:
        """XPPython3's menu, as I_PI_Updater published it (None: not loaded, or no menu)."""
        return getattr(sys.modules.get('XPPython3.I_PI_Updater'), 'XPPython3_Menu', None)

    def addMenu(self) -> None:
        """XPPython3 > Devel (after a separator); or, without XPPython3's menu, Plugins > XPPython3 Devel."""
        if self.menuID is not None:
            return
        try:
            parent = self.xppython3Menu()
            name = MENU_NAME
            if parent is not None:
                xp.appendMenuSeparator(parent)
                self.menuSeparator = True
            else:
                parent, name = xp.findPluginsMenu(), FALLBACK_MENU_NAME
            self.menuParent = parent
            self.menuIdx = xp.appendMenuItem(parent, name)
            self.menuID = xp.createMenu(name, parent, self.menuIdx)
            for label, cmd in self.menuItems:
                xp.appendMenuItemWithCommand(self.menuID, label, cmd)
        except Exception:  # pylint: disable=broad-except
            xp.log(f"{TAG} could not create the menu\n{traceback.format_exc()}")

    def removeMenu(self) -> None:
        """Our submenu, its item, and the separator before it (the item's index - 1: they were added last)."""
        try:
            if self.menuID is not None:
                xp.destroyMenu(self.menuID)
            if self.menuParent is not None and self.menuIdx is not None:
                xp.removeMenuItem(self.menuParent, self.menuIdx)
                if self.menuSeparator:
                    xp.removeMenuItem(self.menuParent, self.menuIdx - 1)
        except Exception:  # pylint: disable=broad-except
            xp.log(f"{TAG} could not remove the menu\n{traceback.format_exc()}")
        self.menuID = self.menuParent = self.menuIdx = None
        self.menuSeparator = False

    def XPluginReceiveMessage(self, *_args: Any) -> None:
        pass

    def addCommand(self, name: str, description: str, handler: Callable) -> XPLMCommandRef:
        cmd = xp.createCommand(name, description)
        xp.registerCommandHandler(cmd, handler, 1, None)
        self.commands.append((cmd, handler))
        return cmd

    # ---- Console --------------------------------------------------------------------

    # The Console window is opened and closed as Canvas's are: closing (its close box, the command,
    # exit()) deletes the window, and opening makes a new one. A new X-Plane window is never popped
    # out, so the Console always reopens docked, where it last was while docked (or the default
    # place); its contents (output, history, editor) belong to self.console, and carry on.

    def consoleCommand(self, _commandRef: XPLMCommandRef, phase: int, _refCon: Any) -> int:
        if phase != xp.CommandEnd:
            return 0
        if self.consoleWin is not None:
            self.closeConsoleWindow()
        elif self.ready():
            self.openConsole()
        return 1

    def openConsole(self) -> None:
        if self.console is None or self.consoleWin is not None:
            return
        try:
            (s_left, s_top, s_right, s_bottom) = xp.getScreenBoundsGlobal()
            left, top, right, bottom = self.consoleGeometry or (50, 520, 50 + console.WIDTH, 520 - console.HEIGHT)
            width = min(right - left, s_right - s_left - 10)
            height = min(top - bottom, s_top - s_bottom - 10)
            left = min(max(left, s_left + 5), s_right - 5 - width)          # on the screen
            top = max(min(top, s_top - 5), s_bottom + 5 + height)
            win = xp_imgui.Window(left=left, top=top, right=left + width, bottom=top - height, visible=1,
                                  draw=self.console.draw, contentType=CONTENT_TYPE, binding='bundle',
                                  defaultFontPath=console.font_path(), defaultFontSize=console.FONT_SIZE,
                                  theme=self.console.theme)
            win.setTitle('Console')
            win.setScrolling(False)   # the output pane scrolls on its own
            win.setOnClose(lambda _win: self.closeConsoleWindow())
            xp.setWindowResizingLimits(win.windowID, console.MIN_W, console.MIN_H, MAX_SIZE, MAX_SIZE)
            self.consoleWin = win
            self.console.newWindow(win)
        except Exception:  # pylint: disable=broad-except
            xp.log(f"{console.TAG} FAILED to create the window\n{traceback.format_exc()}")
            self.consoleWin = None

    def closeConsoleWindow(self) -> None:
        """Delete the window (remembering where it was, if docked); the Console itself carries on."""
        if self.consoleWin is None:
            return
        try:
            wid = self.consoleWin.windowID
            if wid is not None and not xp.windowIsPoppedOut(wid):
                self.consoleGeometry = xp.getWindowGeometry(wid)
        except Exception:  # pylint: disable=broad-except
            pass
        self.consoleWin.delete()
        self.consoleWin = None
        if self.console is not None:
            self.console.win = None

    def closeConsole(self) -> None:
        self.closeConsoleWindow()
        if self.console is not None:
            self.console.stop()       # saves history and preferences
            self.console = None
        self.pending = []

    # The Console's reload / quit / close must not run inside its imgui frame:
    # reloading, for example, deletes that very window.
    def requestConsole(self, action: str) -> None:
        self.pending.append(action)
        if self.deferLoop is not None:
            xp.scheduleFlightLoop(self.deferLoop, -1)

    def deferredCallback(self, _since: float, _elapsed: float, _counter: int, _refCon: Any) -> float:
        self.inDeferLoop = True
        try:
            while self.pending:
                action = self.pending.pop(0)
                if action == 'reload':
                    self.pending = []
                    xp.commandOnce(xp.findCommand('XPPython3/reloadScripts'))
                elif action == 'quit':
                    xp.commandOnce(xp.findCommand('sim/operation/quit'))
                elif action == 'close':
                    self.closeConsoleWindow()
                elif callable(action):
                    action()
        except Exception:  # pylint: disable=broad-except
            xp.log(f"{TAG} deferred action failed\n{traceback.format_exc()}")
        finally:
            self.inDeferLoop = False
        return 0


    # ---- for other plugins ----------------------------------------------------------

    def openInImguiCanvas(self, code: str, name: str = 'code') -> bool:
        """Show code (enable() / draw(), as typed there) in ImGui Canvas, opening it if need be -- shortly after, so
        it may be called from a window's draw callback. The sketch it replaces is kept (File > Previous sketches).
        False if Canvas is not available. For another plugin:

            xp.getPluginInstance('xppython3.devel').openInImguiCanvas(code, 'My example')"""
        if self.deferLoop is None or not load():
            return False
        self.pending.append(lambda: self.imguiCanvas.openWith(code, name))
        xp.scheduleFlightLoop(self.deferLoop, -1)
        return True


load()                                                # (usually there: then all this is ready at once)
