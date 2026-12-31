#####################################
# YOU SHOULD NOT NEED TO MODIFY THIS FILE
#
# ImguiHost -- everything an ImGui integration needs that does NOT depend on
# WHERE the frame is displayed: the imgui context, the style/io/key-map setup,
# the per-frame new_frame/begin/render loop, keyboard translation, and teardown.
#
# Window (window.py) hosts it in an XPLMCreateWindowEx window.
# AvionicsDevice (avionics.py) hosts it in an XPLMCreateAvionicsEx device screen.
#
# Subclasses supply four things -- where the frame goes and how focus works:
#     displaySize()      -> (width, height) in imgui pixels
#     callUserDraw()     -> invoke the plugin's draw callback
#     hasInputFocus()    -> bool
#     requestInputFocus(bool)
# and may override isFrontmost() (default True) and makeRenderer().

from types import ModuleType
from typing import Any, Callable, Optional, Self, Union
import time
import traceback

from XPPython3 import xp
from XPPython3.xp_typing import XPLMCursorStatus
from ._binding import BUNDLE, PYIMGUI, resolve_binding

# NOTE: neither `imgui` (pyimgui) nor imgui_bundle is imported here. Which binding a host
# uses is decided PER HOST by the explicit binding= argument (see _binding.py); all binding-specific
# work lives in _adapter_pyimgui.py (pyimgui) / _adapter_bundle.py (imgui_bundle + imgee), imported on demand.
# Likewise neither OpenGL nor .xprenderer is imported here. Both are pulled in by
# makeRenderer() only when contentType selects the OpenGL renderer, so a
# panel-graphics host has no PyOpenGL dependency at all. xprenderer.py carries its
# own "OpenGL not found" message, so that guidance is not lost.


def makeAdapter(kind: str) -> Any:
    """Instantiate the adapter for resolve_binding()'s answer, importing only that one."""
    if kind == PYIMGUI:
        from ._adapter_pyimgui import PyImguiAdapter
        return PyImguiAdapter()
    if kind == BUNDLE:
        from ._adapter_bundle import BundleAdapter
        return BundleAdapter()
    raise ValueError(f"unknown imgui binding {kind!r}")


def loge(s: str) -> None:
    """ log with exception traceback """
    xp.log(f'{s}\n{traceback.format_exc()}')


# Keyboard-focus tracing, to XPPython3Log.txt: set True (e.g. from the Console:
#     import XPPython3.xp_imgui.host as h; h.DEBUG_FOCUS = True
# ) to log every focus change xp_imgui windows see or make.
DEBUG_FOCUS = False


def _focusLog(host: Any, what: str) -> None:
    if DEBUG_FOCUS:
        xp.log(f"[xp_imgui focus] {type(host).__name__} {getattr(host, 'windowID', None)}: {what}")


# The host whose draw callback is running, None outside one. ImGee asks about "the window being drawn" through
# callbacks which take no arguments (VR laser wand, window being moved): see _adapter_bundle.install_host_hooks().
_drawingHost: Optional["ImguiHost"] = None


def drawingHost() -> Optional["ImguiHost"]:
    """The ImguiHost whose draw callback is running, or None."""
    return _drawingHost


class ImguiHost:
    def __init__(self: Self, draw: Optional[Callable] = None, refCon: Optional[Any] = None,
                 contentType: int = xp.WindowContentTypeOpenGL,
                 binding: Union[str, ModuleType, None] = None, defaultFontPath: Optional[str] = None,
                 defaultFontSize: float = 16.0,
                 theme: Optional[Any] = None, drawAfter: Optional[Callable] = None) -> None:
        """theme: the window's color theme (binding='bundle': imgee.themes), applied before each frame
        whenever it has changed:
           * an index into imgee.themes.THEME_NAMES (0 Charcoal ... 5 Paper Light): this
             window's own theme -- getTheme().set(i) changes it later;
           * a themes.SharedTheme: one choice followed by every window given the same object;
           * None (the default): ImGui's own colors, unless draw() sets others.
        For your own styling function, pass themes.SharedTheme(fn), or just call it in draw().
        setTheme() changes it later.

        defaultFontPath: optional TTF/OTF file to use as the default font, instead of:
           * binding='bundle': ImGee's Roboto (imgee.FONT_DIR), with X-Plane's DejaVuSans
             merged in for what Roboto lacks (arrows, most symbols) -- accents, Greek, Cyrillic ...
           * binding='pyimgui': ImGui's built-in font, basic Latin only. A defaultFontPath font
             is loaded, but only its basic Latin glyphs are available (pyimgui is being
             deprecated, so no glyph-range option is provided).
        If it cannot be loaded, the default above is used.
        More fonts, from anywhere, can be added later with binding='bundle' (ImGui 1.92+):
        imgui.get_io().fonts.add_font_from_file_ttf(path, size) in your draw(), then
        imgui.push_font(font, size) / pop_font() -- or io.font_default = font to make it the default.
        With binding='bundle' every window also starts with Markdown's bold, italic, bold-italic and
        code fonts (ImGee's Roboto set, as imgee font roles); imgee.set_font_role() replaces any of them.

        defaultFontSize: the default font's size in pixels (16). ImGui's built-in font, pyimgui's
        default, ignores it.

        binding: which version of python imgui module your draw callback is written against:
           * 'pyimgui' (the default, so existing plugins are unchanged),
           * 'bundle' (the imgui-bundle and imgee packages: from imgui_bundle import imgui; import imgee),
           * or the imported module itself (`binding=imgui`).

        drawAfter: optional drawAfter(windowID, refCon), called each frame AFTER ImGui has drawn the
        window, for your own drawing on top of it: OpenGL calls in an OpenGL window (contentType
        xp.WindowContentTypeOpenGL), panel-graphics calls (xp.drawCalls, xp.textureSourceDrawIn, ...)
        in a panel-graphics one (xp.WindowContentTypePanelGraphics) -- self.contentType says which.
        It runs in X-Plane's coordinates for the window's draw callback: boxels, Y up (no ImGui
        transform). translateImguiToBoxel(x, y) converts an ImGui position, e.g. an item's
        imgui.get_item_rect_min() saved in draw(). setDrawAfter() changes it later.
         """
        if contentType not in (xp.WindowContentTypeOpenGL, xp.WindowContentTypePanelGraphics):
            raise ValueError("xp_imgui contentType must be WindowContentTypeOpenGL or "
                             f"WindowContentTypePanelGraphics, not {contentType}")
        self.drawFunc = draw
        self.refCon = refCon
        self.contentType = contentType
        self.stop = False
        self.useCursors = True       # see setCursorHandling()
        self.scrollingAllowed = True   # see setScrolling()
        self.backgroundAlpha: Optional[float] = None   # see setBackgroundAlpha()
        self.contentScale = (1.0, 1.0) # see Window.setContentScale(): the renderers scale ImGui's output by it
        self.theme: Optional[Any] = None   # see setTheme(); set below, once the binding is known
        self.drawAfter = drawAfter     # see setDrawAfter()
        self._releasePending = False   # see setMouse(): latched mouse release
        self._mouseDown = False        # we are the only source of button state
        self._keyboardReleased = False  # focus lost to something else: don't re-take it (see drawFrame())
        self._hadFocus = False          # keyboard focus at the previous frame (see drawFrame())
        self._lastFrameTime: Optional[float] = None   # see drawFrame(): io.delta_time
        self._mouseInput = False        # setMouse() since the last frame (Window's VR cursor watchdog)
        # What ImGee's host callbacks answer for this host while it draws (see drawingHost()); a Window
        # refreshes them each frame, before drawFrame(): an avionics device is never in VR, nor moved.
        self.vrWand = False             # in VR, pointed at with a laser wand (no hover between clicks)
        self.windowMoving = False       # being moved or resized
        self.imgui_context = None
        self.renderer: Any = None   # set below; declared first so delete() is safe if __init__ raises

        self.bindingName = resolve_binding(binding)
        xp.log(f"[xp_imgui] {type(self).__name__} using {self.bindingName}")
        self.adapter = makeAdapter(self.bindingName)
        self.theme = self._asTheme(theme)

        # Restore whatever context was current when we were called: a window may be created from inside
        # another window's draw callback (a button that opens a second window), and that window's frame
        # must carry on in its own context. Left on ours, its next imgui call runs against a context with
        # no frame in progress -- an assert, or (asserts compiled out) a segfault.
        previous = self.adapter.get_current_context()
        try:
            self.imgui_context = self.adapter.create_context()
            self.adapter.set_current_context(self.imgui_context)
            self.adapter.setup_style()
            self.io = self.adapter.get_io()
            self.configureIO()
            loaded = False
            if defaultFontPath:
                try:
                    self.adapter.load_font(self.io, defaultFontPath, defaultFontSize)
                    loaded = True
                except Exception:  # pylint: disable=broad-except
                    loge(f'xp_imgui: could not load font {defaultFontPath}; using the default font')
            if not loaded:
                try:
                    self.adapter.load_default_font(self.io, defaultFontSize)
                except Exception:  # pylint: disable=broad-except
                    loge('xp_imgui: could not load the default font; using the built-in font')
            try:
                self.adapter.set_font_roles(self.io, defaultFontSize)   # Markdown's bold, italic and code fonts
            except Exception:  # pylint: disable=broad-except
                loge('xp_imgui: could not set the Markdown font roles; bold and italic show in the body font')
            self.renderer = self.makeRenderer(contentType)
        finally:
            if previous is not None:
                self.adapter.set_current_context(previous)

    # ---- setup ---------------------------------------------------------------

    def configureIO(self: Self) -> None:
        self.adapter.configure_io(self.io)

    def makeRenderer(self: Self, contentType: int) -> Any:
        """Pick the renderer for contentType. Imported lazily, see note above.

        Subclasses that cannot support a renderer should override and raise --
        XPRenderer, for instance, needs a windowID and the boxel/native matrix
        chain, which an avionics device does not have.
        """
        return self.adapter.make_renderer(self, contentType)

    # ---- to be supplied by the host ------------------------------------------

    def displaySize(self: Self) -> tuple[float, float]:
        raise NotImplementedError

    def panelOrigin(self: Self) -> tuple[float, float]:
        """Panel coordinates of ImGui's (0, 0) -- the TOP-LEFT of what we draw into.

        XPLMDrawCalls (SDK440_b4+) takes positions in panel coordinates under the
        current transform, with Y up; ImGui is top-left, Y down. The panel-graphics
        renderer therefore translates here and flips Y. Default is an avionics
        screen, whose panel space is (0, 0) at bottom-left, so ImGui's origin is
        (0, height). A window overrides this: its top-left is (left, top).
        """
        return 0.0, self.displaySize()[1]

    def callUserDraw(self: Self) -> None:
        raise NotImplementedError

    def callUserDrawAfter(self: Self) -> None:
        """Call drawAfter (see __init__), after ImGui has rendered this frame."""
        if self.drawAfter is not None:
            self.drawAfter(getattr(self, "windowID", None), self.refCon)

    def hasInputFocus(self: Self) -> bool:
        raise NotImplementedError

    def requestInputFocus(self: Self, req: bool) -> None:
        raise NotImplementedError

    def isFrontmost(self: Self) -> bool:
        """Whether it is reasonable to grab keyboard focus. Windows check
        isWindowInFront; a device screen has no equivalent, so it defaults True."""
        return True

    # ---- the frame -----------------------------------------------------------

    def drawFrame(self: Self) -> None:
        """One imgui frame: set up io, run the user's draw callback between
        new_frame/render, and hand the result to the renderer. Hosts call this
        from their own draw callback, after updating whatever displaySize() reads.
        """
        adapter = self.adapter
        if self.imgui_context is not None:
            adapter.set_current_context(self.imgui_context)
        if self.stop:
            return
        try:
            io = adapter.get_io()
            width, height = self.displaySize()
            if not width or not height:
                return

            hasFocus = self.hasInputFocus()
            if self._hadFocus and not hasFocus and not self._keyboardReleased:
                # Something else took the keyboard: an X-Plane widget, another window, a plugin's
                # takeKeyboardFocus(). X-Plane's losing-focus key callback never reaches us (XPPython3 drops
                # it: X-Plane passes the receiving window's ID, not ours -- display.cpp genericWindowKey), so
                # notice it here. End the edit and leave the keyboard where it went, until a click in the
                # window; otherwise the still-active text field would take focus straight back below.
                _focusLog(self, f"focus taken by something else (want_text_input={io.want_text_input})")
                self._endTextInput()
            self._hadFocus = hasFocus
            if not io.want_text_input:
                self._keyboardReleased = False
            if io.want_text_input and not hasFocus and self.isFrontmost() and not self._keyboardReleased:
                _focusLog(self, "taking focus (text field active)")
                self.requestInputFocus(True)
            elif not io.want_text_input and hasFocus:
                _focusLog(self, "giving focus back (no text field active)")
                self.requestInputFocus(False)
                self._hadFocus = False          # ours to give: not "taken by something else" next frame
                # reset keys otherwise we'll think any keys used to defocus the
                # keyboard are still down!
                adapter.release_all_keys(io)

            adapter.set_display(io, width, height)

            # ImGui's clock is the sum of io.delta_time, and it times everything with it: double-clicks
            # (io.mouse_double_click_time, 0.30 s), toggle and knob animations, spinners, key repeat.
            # A fixed 1/60 made all of them run at (frame rate / 60) x real speed -- at 120 fps a double-
            # click had to land within 0.15 s, so knobs' double-click reset rarely fired. Real time
            # instead, clamped: a stall (window hidden, sim paused) must not jump animations.
            now = time.perf_counter()
            dt = now - self._lastFrameTime if self._lastFrameTime is not None else 1.0 / 60.0
            self._lastFrameTime = now
            io.delta_time = min(max(dt, 1.0e-4), 0.25)

            if self.theme is not None:     # a shared theme (themes.SharedTheme): before begin, so the
                self.theme.follow()        # window background is already in the new colors
            adapter.begin_frame(width, height, self.scrollingAllowed, self.backgroundAlpha)
            global _drawingHost
            outer, _drawingHost = _drawingHost, self     # (a window may draw from inside another's callback)
            try:
                self.callUserDraw()
            finally:
                _drawingHost = outer
            drawData = adapter.end_frame()

            if self.imgui_context is not None:
                adapter.set_current_context(self.imgui_context)
            self.renderer.render(drawData)
            if self.drawAfter is not None:
                self.callUserDrawAfter()

            # imgui has now consumed this frame's button state, so a pending
            # release can safely take effect: the NEXT frame sees the transition
            # and fires the click. See setMouse().
            if self._releasePending:
                adapter.set_mouse_button(io, False)
                self._mouseDown = False
                self._releasePending = False
        except Exception:  # pylint: disable=broad-except
            loge('Exception drawing imgui frame; this host is now stopped')
            self.stop = True

    # ---- input ---------------------------------------------------------------

    def _endTextInput(self: Self) -> None:
        # Without this a text field stays active (clicks outside the window never reach ImGui), so
        # io.want_text_input stays true and drawFrame() would take focus straight back.
        self._keyboardReleased = True
        if self.imgui_context is not None:
            self.adapter.set_current_context(self.imgui_context)
        try:
            self.adapter.end_text_input()
        except Exception:  # pylint: disable=broad-except
            loge('xp_imgui: could not end text input')
        self.adapter.release_all_keys(self.io)

    def handleKey(self: Self, inKey: int, inFlags: int, inVirtualKey: int, losingFocus: int) -> None:
        if losingFocus:
            _focusLog(self, "losingFocus callback")
            # Focus has gone elsewhere (another window, or X-Plane). Don't call takeKeyboardFocus(0)
            # here: that would take it from a window that has just received it.
            self._endTextInput()
            return
        if self.imgui_context is not None:
            self.adapter.set_current_context(self.imgui_context)
        io = self.adapter.get_io()
        if not io.want_text_input:
            return
        self.adapter.handle_key(io, inKey, inFlags, inVirtualKey)

    def setMouse(self: Self, imguiX: float, imguiY: float, down: Optional[bool] = None) -> None:
        """Feed a mouse position (already in imgui space) and optionally button state.

        The release is LATCHED rather than applied immediately. ImGui only counts a
        click when it sees mouse_down true at one new_frame() and false at a later
        one; X-Plane can deliver press and release between two draws, so clearing
        the button here would make imgui miss the press entirely -- widgets
        highlight on hover but never activate. Instead we let the press stand for at
        least one frame and drop it in drawFrame() after render().
        """
        if self.imgui_context is not None:
            self.adapter.set_current_context(self.imgui_context)
        self._mouseInput = True
        self.adapter.set_mouse_pos(self.io, imguiX, imguiY)
        if down is not None:
            self.setMouseButton(down)

    def addWheel(self: Self, axis: int, clicks: int) -> None:
        """Accumulate a scroll-wheel event.

        axis is X-Plane's convention (XPLMHandleMouseWheel_f): 0 = vertical,
        1 = horizontal. imgui consumes and zeroes these itself during new_frame,
        so accumulating here is correct -- were that not so, a single scroll would
        run away.
        """
        if self.imgui_context is not None:
            self.adapter.set_current_context(self.imgui_context)
        self.adapter.add_wheel(self.io, axis, clicks)

    def setMouseButton(self: Self, down: bool) -> None:
        """Change button state WITHOUT touching the position.

        Separate from setMouse() because a release must keep the cursor where it
        was: imgui only fires a widget if the release lands on it.
        """
        if self.imgui_context is not None:
            self.adapter.set_current_context(self.imgui_context)
        if down:
            self.adapter.set_mouse_button(self.io, True)
            self._mouseDown = True
            if self._keyboardReleased:
                _focusLog(self, "click in the window: may take focus again")
            self._keyboardReleased = False      # a click in the window: it may take focus again
            self._releasePending = False
        elif self._mouseDown:
            self._releasePending = True         # drop it after imgui has seen it
        else:
            self._releasePending = False

    # ---- cursors -------------------------------------------------------------

    def invalidateMouse(self: Self) -> None:
        """Tell ImGui there is no mouse (it left the window): clears hover and, with
        cursors on, stops drawing the software cursor."""
        if self.imgui_context is None:
            return
        self.adapter.set_current_context(self.imgui_context)
        self.adapter.invalidate_mouse(self.io)
        if self.useCursors:
            self.adapter.set_draw_cursor(self.io, False)

    def setCursorHandling(self: Self, enabled: bool) -> None:
        """ImGui-drawn cursors: on (the default, as in FlyWithLua), X-Plane's cursor is hidden over the
        window and ImGui draws its own, in the shape each widget asks for (I-beam over text input,
        hand over links and tooltip targets, resize arrows...); off, X-Plane's usual arrow, and those
        requests are ignored. Windows only: an avionics device's cursor callback always returns
        xp.CursorDefault, so X-Plane's cursor is shown over it whatever this is set to. Turning them off hands the cursor back to X-Plane."""
        self.useCursors = bool(enabled)
        if not self.useCursors and self.imgui_context is not None:
            self.adapter.set_current_context(self.imgui_context)
            self.adapter.set_draw_cursor(self.io, False)

    def getCursorHandling(self: Self) -> bool:
        return self.useCursors

    def setScrolling(self: Self, allowed: bool) -> None:
        """Allow (default) or forbid scrolling of the window as a whole (FlyWithLua's
        float_wnd_set_scrolling). Forbidden: no scrollbars, and the mouse wheel never scrolls
        the page, so content taller than the window is clipped. Child regions you create
        with imgui.begin_child() still scroll. Applies from the next frame."""
        self.scrollingAllowed = bool(allowed)

    def getScrolling(self: Self) -> bool:
        return self.scrollingAllowed

    def setBackgroundAlpha(self: Self, alpha: Optional[float]) -> None:
        """Opacity of the window's ImGui background: 0.0 (none is drawn) to 1.0 (opaque), or None (the
        default) for the theme's own. What draw() draws with OpenGL or panel graphics is behind ImGui, so
        with 0.0 it shows, under the widgets, popups and tooltips; drawAfter() draws over them instead.
        Only the window's background: the widgets, child windows, popups and window border keep their colors.
        Applies from the next frame, whatever the theme."""
        if alpha is not None:
            alpha = float(alpha)
            if not 0.0 <= alpha <= 1.0:
                raise ValueError(f"background alpha must be 0.0 to 1.0, or None, not {alpha}")
        self.backgroundAlpha = alpha

    def getBackgroundAlpha(self: Self) -> Optional[float]:
        return self.backgroundAlpha

    def setDrawAfter(self: Self, fn: Optional[Callable]) -> None:
        """drawAfter(windowID, refCon) to call after ImGui draws each frame, or None. See __init__."""
        self.drawAfter = fn

    def getDrawAfter(self: Self) -> Optional[Callable]:
        return self.drawAfter

    def setTheme(self: Self, theme: Optional[Any]) -> None:
        """Change the window's theme: a THEME_NAMES index, a themes.SharedTheme, or None to stop (see
        __init__). Applied before the next frame; with None the window keeps its current colors."""
        new = self._asTheme(theme)
        if self.theme is not None and self.imgui_context is not None:
            self.theme.forget(self.imgui_context)
        self.theme = new

    def _asTheme(self: Self, theme: Any) -> Optional[Any]:
        """theme= / setTheme()'s argument as something with follow() and forget(): an index is wrapped
        in a SharedTheme of the window's own."""
        if theme is None or (hasattr(theme, "follow") and hasattr(theme, "forget")):
            return theme
        if isinstance(theme, bool) or not isinstance(theme, int):
            raise TypeError(f"theme must be a THEME_NAMES index, a themes.SharedTheme or None, not {theme!r}")
        if self.bindingName != BUNDLE:
            raise ValueError("a theme index needs binding='bundle' (the themes are ImGee's)")
        from imgee import themes           # (only now, for a window that uses them)
        if not 0 <= theme < len(themes.THEME_NAMES):
            raise ValueError(f"theme index {theme} is not in 0..{len(themes.THEME_NAMES) - 1} (themes.THEME_NAMES)")
        return themes.SharedTheme(theme)

    def getTheme(self: Self) -> Optional[Any]:
        return self.theme

    def cursorStatus(self: Self) -> XPLMCursorStatus:
        """XPLM cursor status for a mouse that is over our content. With cursors on,
        X-Plane's cursor is hidden and ImGui draws its own."""
        if not self.useCursors or self.imgui_context is None:
            return xp.CursorDefault
        self.adapter.set_current_context(self.imgui_context)
        self.adapter.set_draw_cursor(self.io, True)
        return xp.CursorHidden

    # ---- teardown ------------------------------------------------------------

    def deleteHost(self: Self) -> None:
        """Release the renderer and the imgui context. Subclasses call this from
        their own delete(), and destroy their window/device separately.

        Order matters: the renderer owns the font texture and reaches through
        io.fonts, so it must shut down while the context is still alive.
        """
        # As in __init__: a window may be deleted from inside another window's draw callback, whose frame
        # must carry on in its own context afterwards (destroy_context leaves the dying context current).
        dying = self.imgui_context
        previous = self.adapter.get_current_context() if dying is not None else None
        try:
            self._deleteHost()
        finally:
            if previous is not None and not (previous is dying or previous == dying):
                self.adapter.set_current_context(previous)

    def _deleteHost(self: Self) -> None:
        if self.renderer is not None:
            if self.imgui_context is not None:
                self.adapter.set_current_context(self.imgui_context)   # the renderer reaches through io.fonts
            self.renderer.shutdown()
            self.renderer = None
        if self.imgui_context is not None:
            # Tooltip (timed-tooltip) state is keyed by context; drop it with the context.
            # Only if that module was ever imported, so no binding is imported for this.
            if self.theme is not None:                       # a shared theme's note of this window
                self.theme.forget(self.imgui_context)
            # (imgee -- ImGee's C++ -- forgets its own per-window state: images, font roles)
            self.adapter.destroy_context(self.imgui_context)
            self.imgui_context = None
