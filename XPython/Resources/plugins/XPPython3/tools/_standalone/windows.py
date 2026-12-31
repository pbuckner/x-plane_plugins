"""Host windows: StandaloneWindow (an ImguiHost in a GLFW window), StandalonePanelWindow, and the Runner
that owns them and runs the frame loop."""
import argparse
import ctypes
import os
import traceback
from typing import Any, Callable, Optional

import OpenGL.GL as GL

from .fake_xp import XP              # (first: installs the fake xp, which xp_imgui imports)
from .glfw_lib import (GLFW_COCOA_RETINA_FRAMEBUFFER, GLFW_FOCUSED, GLFW_HOVERED, GLFW_MOD_ALT, GLFW_MOD_CONTROL,
                       GLFW_MOD_SHIFT, GLFW_MOD_SUPER, GLFW_PRESS, GLFW_RELEASE, GLFW_VISIBLE, CharFn, EnterFn,
                       KeyFn, ScrollFn, _D, _W, _pair, glfw)
from .paths import FONT_DIR, XPLANE

# (after the fake xp, which it imports)
from XPPython3.xp_imgui._binding import BUNDLE  # pylint: disable=wrong-import-order
from XPPython3.xp_imgui.host import ImguiHost  # pylint: disable=wrong-import-order


class StandaloneWindow(ImguiHost):
    """An ImguiHost in a GLFW window: what xp_imgui.Window is to an X-Plane window."""
    _next_id = 1

    def __init__(self, run: "Runner", draw: Callable, title: str, size: tuple[int, int], gl: bool,
                 font_path: Optional[str], font_size: float, theme: Any, x1: bool, binding: str = BUNDLE) -> None:
        self.run = run
        self.windowID = StandaloneWindow._next_id
        StandaloneWindow._next_id += 1
        self.title = title
        self.size = size
        self.fb_scale = (1.0, 1.0)
        self.x1 = x1
        self.render_geometry = False
        self.on_close: Optional[Callable] = None
        self.mouse_inside = False
        self._chars: list[int] = []
        self._keys: list[tuple[int, int, int]] = []
        self._wheel = [0.0, 0.0]
        self._button = False
        self._cursor_shape = -1
        glfw.glfwWindowHint(GLFW_VISIBLE, 0 if run.hidden else 1)
        glfw.glfwWindowHint(GLFW_COCOA_RETINA_FRAMEBUFFER, 0 if x1 else 1)
        self.handle = glfw.glfwCreateWindow(size[0], size[1], title.encode(), None, run.share)
        if not self.handle:
            raise RuntimeError("glfwCreateWindow failed")
        if run.share is None:
            run.share = self.handle                      # one GL namespace: textures work in every window
        glfw.glfwMakeContextCurrent(self.handle)
        glfw.glfwSwapInterval(1)
        self._callbacks = (ScrollFn(self._on_scroll), CharFn(self._on_char), KeyFn(self._on_key),
                           EnterFn(self._on_enter))
        glfw.glfwSetScrollCallback(self.handle, ctypes.cast(self._callbacks[0], _W))
        glfw.glfwSetCharCallback(self.handle, ctypes.cast(self._callbacks[1], _W))
        glfw.glfwSetKeyCallback(self.handle, ctypes.cast(self._callbacks[2], _W))
        glfw.glfwSetCursorEnterCallback(self.handle, ctypes.cast(self._callbacks[3], _W))
        run.current = self
        super().__init__(draw=draw, contentType=XP.WindowContentTypeOpenGL if gl else XP.WindowContentTypePanelGraphics,
                         binding=binding, defaultFontPath=font_path, defaultFontSize=font_size,
                         theme=theme)
        self._imgui = self.adapter.imgui
        self._bundle = self.bindingName == BUNDLE
        self._keymap: dict[int, Any] = {}
        self._releases: list[int] = []                   # pyimgui: keys to release in the next frame
        if self._bundle:
            self._keymap = self._make_keymap()
        else:
            self._configure_pyimgui()
        if not x1 and self._bundle:                                       # render at the backing scale (fonts too, ImGui 1.92+)
            set_display = self.adapter.set_display

            def set_display_scaled(io: Any, width: float, height: float) -> None:
                set_display(io, width, height)
                io.display_framebuffer_scale = self._imgui.ImVec2(*self.fb_scale)
            self.adapter.set_display = set_display_scaled   # type: ignore[method-assign]

    # ---- ImguiHost ----
    def displaySize(self) -> tuple[float, float]:
        return float(self.size[0]), float(self.size[1])

    def panelOrigin(self) -> tuple[float, float]:
        return 0.0, float(self.size[1])

    def callUserDraw(self) -> None:
        if self.drawFunc is not None:
            self.drawFunc(self.windowID, self.refCon)

    def callUserDrawAfter(self) -> None:
        """drawAfter, as in X-Plane: after ImGui has drawn, in X-Plane's coordinates -- the window where
        getWindowGeometry() says (its place on the screen), taken to this window's GL space here. (ImGui itself
        draws in the window's own space: render_geometry, around it.)"""
        if self.drawAfter is None:
            return
        self.render_geometry = False
        left, _top, _right, bottom = XP.getWindowGeometry(self.windowID) or (0, 0, 0, 0)
        panel = self.contentType == XP.WindowContentTypePanelGraphics
        if panel:
            XP._panel_begin(left, bottom)                # pylint: disable=protected-access
        else:
            GL.glMatrixMode(GL.GL_MODELVIEW)
            GL.glPushMatrix()
            GL.glLoadIdentity()
            GL.glTranslatef(-left, -bottom, 0)
        try:
            super().callUserDrawAfter()
        finally:
            if panel:
                XP._panel_end()                          # pylint: disable=protected-access
            else:
                GL.glMatrixMode(GL.GL_MODELVIEW)
                GL.glPopMatrix()
            self.render_geometry = True

    def hasInputFocus(self) -> bool:
        return bool(glfw.glfwGetWindowAttrib(self.handle, GLFW_FOCUSED))

    def requestInputFocus(self, req: bool) -> None:
        pass

    # xprenderer_bundle's coordinate chain (an X-Plane window's boxels are our points, Y up)
    def translateImguiToBoxel(self, x: float, y: float) -> tuple[int, int]:
        return int(x), int(self.size[1] - y)

    def boxelsToNative(self, x: float, y: float) -> tuple[int, int]:
        return int(x * self.fb_scale[0]), int(y * self.fb_scale[1])

    # xp_imgui.Window conveniences the plugins call
    def setTitle(self, title: str) -> None:
        glfw.glfwSetWindowTitle(self.handle, title.encode())

    def setOnClose(self, fn: Callable) -> None:
        self.on_close = fn

    def setVisible(self, visible: bool) -> None:
        pass

    def isVisible(self) -> bool:
        return True

    def delete(self) -> None:
        self.run.close_window(self)

    # ---- GLFW input ----
    def _on_scroll(self, _w: int, dx: float, dy: float) -> None:
        self._wheel[0] += dx
        self._wheel[1] += dy

    def _on_char(self, _w: int, codepoint: int) -> None:
        # As XPPython3's adapter does in X-Plane: no characters while Alt (Option) is held, so Alt+key is a
        # shortcut (e.g. Meta in the canvas editors) and doesn't also type Option's character (Option+F: "ƒ").
        if GLFW_PRESS in (glfw.glfwGetKey(self.handle, 342), glfw.glfwGetKey(self.handle, 346)):   # left/right Alt
            return
        self._chars.append(codepoint)

    def _on_key(self, _w: int, key: int, _scancode: int, action: int, mods: int) -> None:
        self._keys.append((key, action, mods))

    def _on_enter(self, _w: int, entered: int) -> None:
        self.mouse_inside = bool(entered)

    def _make_keymap(self) -> dict[int, Any]:
        K = self._imgui.Key
        m = {32: K.space, 39: K.apostrophe, 44: K.comma, 45: K.minus, 46: K.period, 47: K.slash, 59: K.semicolon,
             61: K.equal, 91: K.left_bracket, 92: K.backslash, 93: K.right_bracket, 96: K.grave_accent,
             256: K.escape, 257: K.enter, 258: K.tab, 259: K.backspace, 260: K.insert, 261: K.delete,
             262: K.right_arrow, 263: K.left_arrow, 264: K.down_arrow, 265: K.up_arrow, 266: K.page_up,
             267: K.page_down, 268: K.home, 269: K.end, 335: K.keypad_enter,
             340: K.left_shift, 341: K.left_ctrl, 342: K.left_alt, 343: K.left_super,
             344: K.right_shift, 345: K.right_ctrl, 346: K.right_alt, 347: K.right_super}
        for i in range(10):
            m[48 + i] = getattr(K, f"_{i}")
        for i in range(26):
            m[65 + i] = getattr(K, chr(97 + i))
        for i in range(12):
            m[290 + i] = getattr(K, f"f{i + 1}")
        return m

    def _configure_pyimgui(self) -> None:
        """pyimgui (ImGui 1.82) looks keys up by number, in io.keys_down[512]: GLFW's numbers here, not X-Plane's
        (the fake xp's VK_* are past its end). And no imgui.ini written in the current folder."""
        im, km = self._imgui, self.io.key_map
        for name, key in (("TAB", 258), ("LEFT_ARROW", 263), ("RIGHT_ARROW", 262), ("UP_ARROW", 265),
                          ("DOWN_ARROW", 264), ("PAGE_UP", 266), ("PAGE_DOWN", 267), ("HOME", 268), ("END", 269),
                          ("INSERT", 260), ("DELETE", 261), ("BACKSPACE", 259), ("SPACE", 32), ("ENTER", 257),
                          ("ESCAPE", 256), ("PAD_ENTER", 335), ("A", 65), ("C", 67), ("V", 86), ("X", 88),
                          ("Y", 89), ("Z", 90)):
            km[getattr(im, f"KEY_{name}")] = key
        self.io.ini_file_name = None

    def _feed_keys_pyimgui(self, io: Any) -> None:
        """This frame's keys and characters into pyimgui. It sees only which keys are down at each frame, so a key
        pressed and released since the last one is released in the next."""
        for key in self._releases:
            io.keys_down[key] = False
        self._releases.clear()
        pressed = set()
        for key, action, _mods in self._keys:
            if not 0 <= key < 512:                       # (GLFW_KEY_UNKNOWN is -1)
                continue
            if action == GLFW_PRESS:
                io.keys_down[key] = True
                pressed.add(key)
            elif action == GLFW_RELEASE:
                if key in pressed:
                    self._releases.append(key)
                else:
                    io.keys_down[key] = False
        self._keys.clear()
        # The modifier keys themselves (left, right): an event's mods may still have the one it releases.
        down = io.keys_down
        io.key_shift = bool(down[340] or down[344])
        io.key_ctrl = bool(down[341] or down[345] or down[343] or down[347])      # Cmd acts as Ctrl
        io.key_alt = bool(down[342] or down[346])

    def feed_input(self) -> None:
        """This frame's GLFW input into ImGui (before drawFrame)."""
        io = self.io
        mx, my = _pair(glfw.glfwGetCursorPos, self.handle, _D)
        # Ask GLFW rather than rely on the cursor-enter callback alone: a window that opens UNDER the cursor
        # gets no enter event, so the mouse would stay "absent" (clicks ignored) until it left and came back.
        w, h = self.size
        self.mouse_inside = (bool(glfw.glfwGetWindowAttrib(self.handle, GLFW_HOVERED))
                             or (self.mouse_inside and 0 <= mx < w and 0 <= my < h))
        if self.mouse_inside or self._button:
            self.setMouse(mx, my)
        else:
            self.invalidateMouse()
        down = glfw.glfwGetMouseButton(self.handle, 0) == GLFW_PRESS
        if down != self._button:
            self._button = down
            self.setMouseButton(down)
        for b in (1, 2):                                 # right / middle: straight through
            pressed = glfw.glfwGetMouseButton(self.handle, b) == GLFW_PRESS
            if self._bundle:
                io.add_mouse_button_event(b, pressed)
            else:
                io.mouse_down[b] = pressed
        if self._wheel[0] or self._wheel[1]:
            if self._bundle:
                io.add_mouse_wheel_event(self._wheel[0], self._wheel[1])
            else:
                io.mouse_wheel_horizontal += self._wheel[0]
                io.mouse_wheel += self._wheel[1]
            self._wheel = [0.0, 0.0]
        if self._bundle:
            self._feed_keys_bundle(io)
        else:
            self._feed_keys_pyimgui(io)
        for c in self._chars:
            io.add_input_character(c)
        self._chars.clear()

    def _feed_keys_bundle(self, io: Any) -> None:
        K = self._imgui.Key
        for key, action, mods in self._keys:
            io.add_key_event(K.mod_shift, bool(mods & GLFW_MOD_SHIFT))
            io.add_key_event(K.mod_ctrl, bool(mods & (GLFW_MOD_CONTROL | GLFW_MOD_SUPER)))   # Cmd acts as Ctrl
            io.add_key_event(K.mod_alt, bool(mods & GLFW_MOD_ALT))
            k = self._keymap.get(key)
            if k is not None and action in (GLFW_PRESS, GLFW_RELEASE):
                io.add_key_event(k, action == GLFW_PRESS)
        self._keys.clear()

    def update_cursor(self) -> None:
        """ImGui's requested cursor shape -> the OS cursor (instead of ImGui drawing one)."""
        shape = int(self._imgui.get_mouse_cursor())
        if shape == self._cursor_shape:
            return
        self._cursor_shape = shape
        def cursor_id(name: str) -> int:
            if self._bundle:
                return int(getattr(self._imgui.MouseCursor_, name))
            return int(getattr(self._imgui, f"MOUSE_CURSOR_{name.upper()}"))
        glfw_shape = {cursor_id("text_input"): 0x36002, cursor_id("hand"): 0x36004, cursor_id("resize_ew"): 0x36005,
                      cursor_id("resize_ns"): 0x36006, cursor_id("resize_all"): 0x36009,
                      cursor_id("not_allowed"): 0x3600A}.get(shape)
        cursor = self.run.cursor(glfw_shape) if glfw_shape else None
        glfw.glfwSetCursor(self.handle, cursor)

    def frame(self) -> None:
        glfw.glfwMakeContextCurrent(self.handle)
        self.run.current = self
        self.size = _pair(glfw.glfwGetWindowSize, self.handle)
        fw, fh = _pair(glfw.glfwGetFramebufferSize, self.handle)
        w, h = self.size
        self.fb_scale = (fw / w if w else 1.0, fh / h if h else 1.0)
        self.feed_input()
        GL.glViewport(0, 0, fw, fh)
        GL.glDisable(GL.GL_SCISSOR_TEST)
        GL.glClearColor(0.1, 0.1, 0.12, 1.0)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        GL.glOrtho(0, w, 0, h, -1, 1)                    # X-Plane's window space: points, Y up
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        self.render_geometry = True
        try:
            self.drawFrame()
        finally:
            self.render_geometry = False
        self.update_cursor()


class StandalonePanelWindow:
    """A GLFW window with a plain draw callback -- what a WindowContentTypePanelGraphics X-Plane window is (Panel
    Canvas's display: the fake xp's panel graphics draw with OpenGL), or, panel=False, a WindowContentTypeOpenGL
    one (OpenGL Canvas's: the callback draws with OpenGL itself). No ImGui in it."""
    _next_id = 10000

    def __init__(self, run: "Runner", draw: Callable, title: str, size: tuple[int, int], x1: bool,
                 panel: bool = True) -> None:
        self.run = run
        self.panel = panel
        self.drawFunc = draw
        self.windowID = StandalonePanelWindow._next_id
        StandalonePanelWindow._next_id += 1
        self.title = title
        self.size = size
        self.fb_scale = (1.0, 1.0)
        self.render_geometry = False
        self.on_close: Optional[Callable] = None
        self.stop = False
        glfw.glfwWindowHint(GLFW_VISIBLE, 0 if run.hidden else 1)
        glfw.glfwWindowHint(GLFW_COCOA_RETINA_FRAMEBUFFER, 0 if x1 else 1)
        self.handle = glfw.glfwCreateWindow(size[0], size[1], title.encode(), None, run.share)
        if not self.handle:
            raise RuntimeError("glfwCreateWindow failed")
        if run.share is None:
            run.share = self.handle

    # xp_imgui.Window conveniences the plugins call
    def setTitle(self, title: str) -> None:
        self.title = title
        glfw.glfwSetWindowTitle(self.handle, title.encode())

    def setOnClose(self, fn: Callable) -> None:
        self.on_close = fn

    def setVisible(self, visible: bool) -> None:
        pass

    def isVisible(self) -> bool:
        return True

    def delete(self) -> None:
        self.run.close_window(self)

    def deleteHost(self) -> None:
        pass

    def frame(self) -> None:
        glfw.glfwMakeContextCurrent(self.handle)
        self.run.current = self
        self.size = _pair(glfw.glfwGetWindowSize, self.handle)
        fw, fh = _pair(glfw.glfwGetFramebufferSize, self.handle)
        w, h = self.size
        self.fb_scale = (fw / w if w else 1.0, fh / h if h else 1.0)
        GL.glViewport(0, 0, fw, fh)
        GL.glDisable(GL.GL_SCISSOR_TEST)
        GL.glClearColor(0.1, 0.1, 0.12, 1.0)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        GL.glOrtho(0, w, 0, h, -1, 1)                    # X-Plane's window space: points, Y up
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        if self.stop:
            return
        # As in X-Plane, the draw callback draws in global coordinates: the window is where getWindowGeometry()
        # says (its place on the screen). Those are taken to this window's GL space here.
        left, _top, _right, bottom = XP.getWindowGeometry(self.windowID) or (0, 0, 0, 0)
        if self.panel:
            XP._panel_begin(left, bottom)                # pylint: disable=protected-access
        else:
            GL.glTranslatef(-left, -bottom, 0)
        try:
            self.drawFunc(self.windowID, None)
        except Exception:  # pylint: disable=broad-except
            traceback.print_exc()
            self.stop = True
        finally:
            if self.panel:
                XP._panel_end()                          # pylint: disable=protected-access


class Runner:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.hidden = bool(args.hidden)
        self.windows: list[StandaloneWindow] = []
        self.current: Optional[StandaloneWindow] = None
        self._cursors: dict[int, int] = {}
        self._reported_stops: set = set()
        self.later: list[Callable[[], None]] = []        # run between two passes, outside every window's frame
        self.cycle = 0                                   # passes of loop(), the first is 1: xp.getCycleNumber()
        # A GL context from the start, as X-Plane always has one: code runs before any window is open (a canvas
        # applies its sketch -- enable() creating textures -- as it is made) and after the last closes
        # (disable()). A hidden 1 x 1 window holds it; every window shares its textures (share), and it is
        # current whenever no window's is.
        glfw.glfwWindowHint(GLFW_VISIBLE, 0)
        self.base = glfw.glfwCreateWindow(1, 1, b"XPPython3 standalone (GL context)", None, None)
        if not self.base:
            raise RuntimeError("glfwCreateWindow failed (the base GL context)")
        self.share: Optional[int] = self.base
        glfw.glfwMakeContextCurrent(self.base)

    def window_of(self, windowID: Any) -> Optional[StandaloneWindow]:
        return next((w for w in self.windows if w.windowID == windowID), None)

    def cursor(self, shape: int) -> int:
        if shape not in self._cursors:
            self._cursors[shape] = glfw.glfwCreateStandardCursor(shape)
        return self._cursors[shape]

    def open_window(self, draw: Callable, title: str, size: tuple[int, int], theme: Any = None,
                    font_path: Optional[str] = None, font_size: Optional[float] = None) -> StandaloneWindow:
        a = self.args
        # May be called from inside another window's draw callback (a button that opens a window): give
        # that window its GL context back afterwards (ImguiHost restores the ImGui context itself).
        gl_ctx, current = glfw.glfwGetCurrentContext(), self.current
        try:
            # (pyimgui: ImGui's built-in font unless --font gives one, as an xp_imgui.Window)
            font = font_path or a.font or (default_font() if a.binding == BUNDLE else None)
            win = StandaloneWindow(self, draw, title, size, a.gl, font, font_size or a.font_size or 16, theme, a.x1,
                                   a.binding)
            self.windows.append(win)
        finally:
            if gl_ctx:
                glfw.glfwMakeContextCurrent(gl_ctx)
                self.current = current
        return win

    def open_panel_window(self, draw: Callable, title: str, size: tuple[int, int],
                          panel: bool = True) -> StandalonePanelWindow:
        """A panel graphics window -- or, panel=False, an OpenGL one (see StandalonePanelWindow); as open_window(),
        from inside a draw callback too."""
        gl_ctx, current = glfw.glfwGetCurrentContext(), self.current
        try:
            win = StandalonePanelWindow(self, draw, title, size, self.args.x1, panel)
            self.windows.append(win)              # type: ignore[arg-type]
        finally:
            if gl_ctx:
                glfw.glfwMakeContextCurrent(gl_ctx)
                self.current = current
        return win

    def close_window(self, win: StandaloneWindow) -> None:
        if win in self.windows:
            gl_ctx, current = glfw.glfwGetCurrentContext(), self.current    # as in open_window
            glfw.glfwMakeContextCurrent(win.handle)
            self.current = win
            win.deleteHost()
            self.windows.remove(win)
            glfw.glfwDestroyWindow(win.handle)
            if gl_ctx and gl_ctx != win.handle and current in self.windows:
                glfw.glfwMakeContextCurrent(gl_ctx)
                self.current = current
            if not glfw.glfwGetCurrentContext():                          # (its own was current: now none is)
                glfw.glfwMakeContextCurrent(self.base)                    # the base, for what runs next

    def loop(self, frames: Optional[int], screenshot: Optional[str], before_first: Optional[Callable]) -> None:
        n = 0
        if before_first is not None:
            before_first()
        if self.windows and not self.hidden:
            # Started from a terminal, this process is not the active app: make it active and the window key,
            # so the first click goes to the window's content (and keys reach it) without a click on the title.
            glfw.glfwFocusWindow(self.windows[0].handle)
        while self.windows:
            while self.later:
                self.later.pop(0)()
            self.cycle += 1                              # one per pass: every window's frame sees the same number
            glfw.glfwPollEvents()
            for win in list(self.windows):
                if glfw.glfwWindowShouldClose(win.handle):
                    if win.on_close is not None:
                        try:
                            win.on_close(win)
                        except Exception:  # pylint: disable=broad-except
                            traceback.print_exc()
                    self.close_window(win)
            for win in list(self.windows):
                win.frame()
                if win.stop and win not in self._reported_stops:        # once: not every frame
                    self._reported_stops.add(win)
                    print(f"[standalone] window '{win.title}' stopped after an exception (see above)")
            n += 1
            last = frames is not None and n >= frames
            if last and screenshot and self.windows:
                save_screenshot(self.windows[0], screenshot)
            for win in list(self.windows):
                glfw.glfwSwapBuffers(win.handle)
            if last:
                break
        for win in list(self.windows):
            self.close_window(win)


def save_screenshot(win: StandaloneWindow, path: str) -> None:
    from PIL import Image                                # pylint: disable=import-outside-toplevel
    glfw.glfwMakeContextCurrent(win.handle)
    fw, fh = _pair(glfw.glfwGetFramebufferSize, win.handle)
    GL.glPixelStorei(GL.GL_PACK_ALIGNMENT, 1)
    GL.glReadBuffer(GL.GL_BACK)
    data = GL.glReadPixels(0, 0, fw, fh, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE)
    Image.frombytes("RGBA", (fw, fh), bytes(data)).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(path)
    print(f"[standalone] saved {path} ({fw} x {fh})")


def default_font() -> Optional[str]:
    for path in (os.path.join(FONT_DIR, "Roboto-Regular.ttf"),
                 os.path.join(XPLANE, "Resources", "fonts", "DejaVuSans.ttf")):
        if os.path.exists(path):
            return path
    return None
