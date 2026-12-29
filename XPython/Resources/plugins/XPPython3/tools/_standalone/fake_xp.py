"""The fake xp module: just enough of XPPython3.xp for xp_imgui, ImGee and the demo plugins, outside
X-Plane. Importing this module installs it as XPPython3.xp (before anything imports the real one)."""
from contextlib import contextmanager
import ctypes
import math
import os
import sys
import time
import types
from typing import TYPE_CHECKING, Any, Optional

import OpenGL.GL as GL

import XPPython3                                         # (its __init__ is empty: the fake xp goes in, below)

from .glfw_lib import GLFW_FOCUSED, GLFW_PRESS, _I, _pair, glfw
from .paths import FONT_DIR, XPLANE, XPPYTHON3

_START = time.monotonic()                                # "the sim started": getElapsedTime() counts from here

if TYPE_CHECKING:
    from .windows import Runner  # for type-checking


class _Stub(int):
    """An unknown xp attribute: a distinct int (for constants) that can also be called (does nothing)."""

    def __call__(self, *args: Any, **kwargs: Any) -> None:
        return None


class FakeXP(types.ModuleType):
    """Just enough of XPPython3.xp for xp_imgui, ImGee and the demo plugins, outside X-Plane."""
    WindowContentTypeOpenGL = 0
    WindowContentTypePanelGraphics = 1
    CursorDefault, CursorHidden, CursorArrow, CursorCustom = 0, 1, 2, 3
    UpFlag, DownFlag, ShiftFlag, OptionAltFlag, ControlFlag = 16, 8, 1, 2, 4
    JustLeft, JustCenter, JustRight = 0, 1, 2                  # (panel graphics: our own values, used consistently)
    LineCapButt, LineCapRound, LineCapSquare = 0, 1, 2         # (XPLMPanelGraphics.h's values)
    Font_Basic, Font_Proportional = 0, 18                      # (XPLMGraphics.h's values; any other: Font_Basic)
    Tex_GeneralInterface, Tex_Radar_Pilot, Tex_Radar_Copilot = 0, 3, 4   # (XPLMGraphics.h's values)
    Texture_WeatherRadar1, Texture_WeatherRadar2 = 0, 1        # (XPLMPanelGraphics.h's: texture sources)
    # drawString()'s stand-ins for X-Plane's built-in fonts -- the first file that exists. X-Plane draws them with
    # its own DejaVu fonts: these sizes match screenshots of X-Plane's text (a string's width, the letter shapes;
    # its strokes are a little heavier). Without X-Plane's fonts folder: ImGee's Roboto.
    BUILTIN_FONTS = {
        0: ((os.path.join(XPLANE, "Resources", "fonts", "DejaVuSansMono.ttf"),          # Font_Basic
             os.path.join(FONT_DIR, "RobotoMono-Regular.ttf")), 10.0),
        18: ((os.path.join(XPLANE, "Resources", "fonts", "DejaVuSans.ttf"),             # Font_Proportional
              os.path.join(FONT_DIR, "Roboto-Regular.ttf")), 10.5)}

    def __init__(self) -> None:
        super().__init__("XPPython3.xp")
        self._consts: dict[str, _Stub] = {}
        self.run: Optional["Runner"] = None
        self.plugins: dict[str, Any] = {}                      # {signature: instance}: getPluginInstance()
        self._xform: list[tuple[float, float, float, float]] = [(0.0, 0.0, 1.0, 1.0)]   # (tx, ty, sx, sy)
        # Panel graphics (a StandalonePanelWindow's drawing): the full 2D transform -- rotation too --
        # x' = a*x + c*y + e, y' = b*x + d*y + f -- applied to vertices here; the scissor stack (GL pixels).
        self._mat: list[tuple[float, float, float, float, float, float]] = [(1.0, 0.0, 0.0, 1.0, 0.0, 0.0)]
        self._scissor: list[Optional[tuple[int, int, int, int]]] = [None]
        self._line_cap = 0                                     # setLineCap(): LineCapButt until set
        self._fonts: dict[int, list[str]] = {}
        self._text_cache: dict[tuple, tuple[int, int, int, float, float, float, float]] = {}
        self._textures: dict[int, int] = {}
        self._builtin_fonts: dict[int, tuple[int, float]] = {}  # fontID -> (our font handle, size): drawString()
        self._radar_texture: Optional[int] = None              # getTexture(Tex_Radar_*): loaded when first asked
        self._recording: Optional[list] = None                  # beginRetainedDrawing() .. end: the calls, recorded
        self._atlases: dict[int, dict] = {}                     # createTextureAtlas()'s handles -> their images
        self._retained: dict[int, list] = {}                    # endRetainedDrawing()'s handles -> their calls
        self._next_handle = 1

    def __dir__(self) -> list[str]:
        """The real xp's names (from XPPython3/xp.py), so completion (e.g. the canvas editors') lists
        them all -- not only the few defined here; the rest come from __getattr__ on demand."""
        names = set(super().__dir__())
        try:
            import ast  # pylint: disable=import-outside-toplevel
            path = os.path.join(XPPYTHON3, "xp.py")
            with open(path, encoding="utf-8") as f:
                for node in ast.parse(f.read()).body:
                    if isinstance(node, ast.Assign):
                        names.update(t.id for t in node.targets if isinstance(t, ast.Name))
                    elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                        names.add(node.name)
        except (OSError, SyntaxError):
            pass
        return sorted(names)

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        if name not in self._consts:
            self._consts[name] = _Stub(1000 + len(self._consts))
        return self._consts[name]

    # ---- utilities ----
    def getPluginInstance(self, signature: Optional[str] = None) -> Any:
        if signature in self.plugins:
            return self.plugins[signature]
        raise ValueError(f"Signature not found. Try: {list(self.plugins)}")

    @staticmethod
    def log(s: str = "") -> None:
        print(s, flush=True)

    @staticmethod
    def getSystemPath() -> str:
        return XPLANE + os.sep

    @staticmethod
    def getPrefsPath() -> str:
        return os.path.join(XPLANE, "Output", "preferences", "X-Plane.prf")

    @staticmethod
    def getDirectorySeparator() -> str:
        return os.sep

    @staticmethod
    def getElapsedTime() -> float:
        """Seconds since this module loaded -- as X-Plane's, since the sim started (not an arbitrary epoch)."""
        return time.monotonic() - _START

    def getCycleNumber(self) -> int:
        """Frames run so far: one per pass of the standalone loop (every window in it sees the same number) --
        vsync-paced, so the display's refresh rate rather than a sim frame rate. 0 before the loop starts."""
        return self.run.cycle if self.run is not None else 0

    def getScreenSize(self) -> tuple[int, int]:
        x, y, w, h = _I(), _I(), _I(), _I()
        glfw.glfwGetMonitorWorkarea(glfw.glfwGetPrimaryMonitor(), ctypes.byref(x), ctypes.byref(y), ctypes.byref(w),
                                    ctypes.byref(h))
        return (w.value or 1920), (h.value or 1080)

    def getModifierKeys(self) -> int:
        """The modifiers held now, as XPLMGetModifierKeys: ShiftFlag, OptionAltFlag, ControlFlag (Command
        folded in, as X-Plane does on macOS). From GLFW's key state in our windows -- so, as in X-Plane, only
        while one of them has the keyboard. CapsLockFlag is never set (GLFW doesn't report the lock state)."""
        flags = 0
        for win in (self.run.windows if self.run else ()):
            for keys, flag in (((340, 344), self.ShiftFlag),             # GLFW_KEY_LEFT/RIGHT_SHIFT
                               ((342, 346), self.OptionAltFlag),         # ... _ALT (Option)
                               ((341, 345, 343, 347), self.ControlFlag)):  # ... _CONTROL, _SUPER (Command)
                if any(glfw.glfwGetKey(win.handle, k) == GLFW_PRESS for k in keys):
                    flags |= flag
        return flags

    # ---- windows (by the host's windowID) ----
    def getWindowGeometry(self, windowID: Any) -> Optional[tuple[int, int, int, int]]:
        win = self.run.window_of(windowID) if self.run else None
        if win is None:
            return None
        if win.render_geometry:                  # while rendering: the GL space the renderer draws in
            w, h = win.size
            return 0, h, w, 0
        x, y = _pair(glfw.glfwGetWindowPos, win.handle)
        w, h = win.size
        sh = self.getScreenSize()[1]
        return x, sh - y, x + w, sh - y - h

    def setWindowGeometry(self, windowID: Any, left: int, top: int, right: int, bottom: int) -> None:
        win = self.run.window_of(windowID) if self.run else None
        if win is not None:
            sh = self.getScreenSize()[1]
            glfw.glfwSetWindowPos(win.handle, int(left), int(sh - top))
            glfw.glfwSetWindowSize(win.handle, max(1, int(right - left)), max(1, int(top - bottom)))

    # Avionics: a device here is a window (its avionicsID is the windowID), so its pop-up's geometry is the window's.
    def getAvionicsGeometry(self, avionicsID: Any) -> Optional[tuple[int, int, int, int]]:
        return self.getWindowGeometry(avionicsID)

    def setAvionicsGeometry(self, avionicsID: Any, left: int, top: int, right: int, bottom: int) -> None:
        self.setWindowGeometry(avionicsID, left, top, right, bottom)

    def isWindowInFront(self, windowID: Any) -> int:
        win = self.run.window_of(windowID) if self.run else None
        return int(win is not None and bool(glfw.glfwGetWindowAttrib(win.handle, GLFW_FOCUSED)))

    def bringWindowToFront(self, windowID: Any) -> None:
        win = self.run.window_of(windowID) if self.run else None
        if win is not None:
            glfw.glfwFocusWindow(win.handle)

    # ---- OpenGL (xprenderer_bundle) ----
    @staticmethod
    def generateTextureNumbers(count: int = 1) -> list[int]:
        ids = GL.glGenTextures(count)
        return [int(i) for i in (ids if count > 1 else [ids])]

    def getTexture(self, textureID: int) -> int:
        """XPLMGetTexture: the OpenGL texture ID of an X-Plane texture. The weather radar's -- pilot's and copilot's
        alike -- is radar_texture.png, a capture of X-Plane's (a G1000's radar returns, 794 x 794). Any other: 0."""
        if textureID not in (self.Tex_Radar_Pilot, self.Tex_Radar_Copilot):
            return 0
        if self._radar_texture is None:
            from PIL import Image                    # pylint: disable=import-outside-toplevel
            img = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "radar_texture.png"))
            img = img.convert("RGBA").transpose(Image.Transpose.FLIP_TOP_BOTTOM)   # (GL's rows: bottom first)
            tex = int(GL.glGenTextures(1))
            GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
            for prm, val in ((GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR), (GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR),
                             (GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE), (GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)):
                GL.glTexParameteri(GL.GL_TEXTURE_2D, prm, val)
            GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
            GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA, img.width, img.height, 0, GL.GL_RGBA,
                            GL.GL_UNSIGNED_BYTE, img.tobytes())
            self._radar_texture = tex
        return self._radar_texture

    @staticmethod
    def bindTexture2d(texNum: int, unit: int = 0) -> None:
        GL.glActiveTexture(GL.GL_TEXTURE0 + unit)
        GL.glBindTexture(GL.GL_TEXTURE_2D, int(texNum))

    @staticmethod
    def setGraphicsState(fog: int = 0, numberTexUnits: int = 0, lighting: int = 0, alphaTesting: int = 0,
                         alphaBlending: int = 0, depthTesting: int = 0, depthWriting: int = 0) -> None:
        (GL.glEnable if numberTexUnits else GL.glDisable)(GL.GL_TEXTURE_2D)
        (GL.glEnable if alphaTesting else GL.glDisable)(GL.GL_ALPHA_TEST)
        if alphaBlending:
            GL.glEnable(GL.GL_BLEND)
            GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        else:
            GL.glDisable(GL.GL_BLEND)
        (GL.glEnable if depthTesting else GL.glDisable)(GL.GL_DEPTH_TEST)
        GL.glDepthMask(bool(depthWriting))
        GL.glDisable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_FOG)

    # ---- panel graphics (pgrenderer_bundle) ----
    def createTexture(self, rgba: bytes, width: int, height: int) -> int:
        tex = int(GL.glGenTextures(1))
        GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
        for p, v in ((GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR), (GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR),
                     (GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE), (GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)):
            GL.glTexParameteri(GL.GL_TEXTURE_2D, p, v)
        GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA, width, height, 0, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, rgba)
        handle = self._next_handle
        self._next_handle += 1
        self._textures[handle] = tex
        return handle

    def destroyTexture(self, tex: int) -> None:
        gl_id = self._textures.pop(tex, None)
        if gl_id is not None:
            GL.glDeleteTextures([gl_id])

    @contextmanager
    def transformContext(self):
        self.transformPush()
        try:
            yield
        finally:
            self.transformPop()
            
    def transformPush(self) -> None:
        self._xform.append(self._xform[-1])
        self._mat.append(self._mat[-1])

    def transformPop(self) -> None:
        if len(self._xform) > 1:
            self._xform.pop()
        if len(self._mat) > 1:
            self._mat.pop()

    def transformTranslate(self, dx: float, dy: float) -> None:        # (as the real one: both required)
        tx, ty, sx, sy = self._xform[-1]
        self._xform[-1] = (tx + sx * dx, ty + sy * dy, sx, sy)
        a, b, c, d, e, f = self._mat[-1]
        self._mat[-1] = (a, b, c, d, a * dx + c * dy + e, b * dx + d * dy + f)

    def transformScale(self, scaleX: float = 1.0, scaleY: float = 1.0) -> None:
        tx, ty, sx, sy = self._xform[-1]
        self._xform[-1] = (tx, ty, sx * scaleX, sy * scaleY)
        a, b, c, d, e, f = self._mat[-1]
        self._mat[-1] = (a * scaleX, b * scaleX, c * scaleY, d * scaleY, e, f)

    def transformRotate(self, centerX: float = 0.0, centerY: float = 0.0, angle: float = 0.0) -> None:
        """Degrees, positive counterclockwise (as XPLMTransformRotate), around (centerX, centerY)."""
        self.transformTranslate(centerX, centerY)
        r = math.radians(angle)
        cs, sn = math.cos(r), math.sin(r)
        a, b, c, d, e, f = self._mat[-1]
        self._mat[-1] = (a * cs + c * sn, b * cs + d * sn, -a * sn + c * cs, -b * sn + d * cs, e, f)
        self.transformTranslate(-centerX, -centerY)

    # ---- panel graphics (XPLMPanelGraphics), for a StandalonePanelWindow: the common calls, with OpenGL ----
    # Colors are packed ABGR (as xp.makeColor's). The less common calls (SVT, map, stencil, touch) are the usual
    # stubs: they do nothing. Retained drawing records and replays (see RETAINABLE); texture atlases and
    # sources draw (see createTextureAtlas()).

    @staticmethod
    def makeColor(red: float = 1, green: float = 1, blue: float = 1, alpha: float = 1) -> int:
        c = [max(0, min(255, int(round(v * 255)))) for v in (red, green, blue, alpha)]
        return (c[3] << 24) | (c[2] << 16) | (c[1] << 8) | c[0]

    @staticmethod
    def _rgba(color: int) -> tuple[float, float, float, float]:
        return ((color & 0xFF) / 255.0, ((color >> 8) & 0xFF) / 255.0, ((color >> 16) & 0xFF) / 255.0,
                ((color >> 24) & 0xFF) / 255.0)

    def _xy(self, x: float, y: float) -> tuple[float, float]:
        a, b, c, d, e, f = self._mat[-1]
        return a * x + c * y + e, b * x + d * y + f

    def _prim(self, mode: int, vertices: Any, color: Optional[int] = None, width: Optional[float] = None,
              dash: Optional[float] = None) -> None:
        """vertices: (x, y) with color, or (x, y, color) -- each through the current transform."""
        win = self.run.current if self.run else None
        fx = win.fb_scale[0] if win is not None else 1.0
        GL.glDisable(GL.GL_TEXTURE_2D)
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        if mode in (GL.GL_LINES, GL.GL_LINE_STRIP, GL.GL_LINE_LOOP) and not dash and (width or 1.0) > 1.0:
            self._wide_lines(mode, list(vertices), color, width or 1.0)
            return
        GL.glLineWidth(max(1.0, (width or 1.0) * fx))
        if dash:
            GL.glEnable(GL.GL_LINE_STIPPLE)
            GL.glLineStipple(max(1, int(dash * fx / 8)), 0x00FF)    # (8 bits on, 8 off: dash on, dash off)
        GL.glBegin(mode)
        for v in vertices:
            GL.glColor4f(*self._rgba(v[2] if color is None else color))
            GL.glVertex2f(*self._xy(v[0], v[1]))
        GL.glEnd()
        if dash:
            GL.glDisable(GL.GL_LINE_STIPPLE)
        GL.glLineWidth(1.0)

    def setLineCap(self, lineCap: int = 0) -> None:
        self._line_cap = lineCap

    def _wide_lines(self, mode: int, vs: list, color: Optional[int], width: float) -> None:
        """Lines wider than 1 point as rectangles: GL's wide lines end parallel to an axis, not square to the
        line, so their ends -- and setLineCap()'s caps -- would be wrong on a diagonal. Caps at the ends of each
        line (GL_LINES) or of the strip (a loop has none); the corners of a strip or loop are filled with a
        disk (a round join: the SDK doesn't say how X-Plane joins them). Dashed lines stay GL lines (fx above)."""
        if mode == GL.GL_LINES:
            segs = [(vs[i], vs[i + 1]) for i in range(0, len(vs) - 1, 2)]
        else:
            segs = list(zip(vs, vs[1:])) + ([(vs[-1], vs[0])] if mode == GL.GL_LINE_LOOP and len(vs) > 2 else [])
        if not segs:
            return
        r = width / 2.0
        cap = self._line_cap
        fixed = None if color is None else self._rgba(color)

        def col(v: Any) -> tuple[float, float, float, float]:
            return self._rgba(v[2]) if fixed is None else fixed
        for k, (a, b) in enumerate(segs):
            ax, ay = self._xy(a[0], a[1])
            bx, by = self._xy(b[0], b[1])
            n = math.hypot(bx - ax, by - ay)
            if n == 0:
                continue
            ux, uy = (bx - ax) / n * r, (by - ay) / n * r          # along the line
            nx, ny = -uy, ux                                       # across it
            if mode == GL.GL_LINES:
                start_end, end_end = True, True
            else:
                start_end = mode == GL.GL_LINE_STRIP and k == 0
                end_end = mode == GL.GL_LINE_STRIP and k == len(segs) - 1
            ext_a = 1.0 if start_end and cap == self.LineCapSquare else 0.0   # square: a half square past each end
            ext_b = 1.0 if end_end and cap == self.LineCapSquare else 0.0
            pax, pay = ax - ux * ext_a, ay - uy * ext_a
            pbx, pby = bx + ux * ext_b, by + uy * ext_b
            GL.glBegin(GL.GL_QUADS)
            GL.glColor4f(*col(a))
            GL.glVertex2f(pax + nx, pay + ny)
            GL.glColor4f(*col(b))
            GL.glVertex2f(pbx + nx, pby + ny)
            GL.glVertex2f(pbx - nx, pby - ny)
            GL.glColor4f(*col(a))
            GL.glVertex2f(pax - nx, pay - ny)
            GL.glEnd()
            if start_end and cap == self.LineCapRound:
                self._disk(ax, ay, r, col(a))
            if end_end and cap == self.LineCapRound:
                self._disk(bx, by, r, col(b))
            if mode != GL.GL_LINES and not end_end and (k < len(segs) - 1 or mode == GL.GL_LINE_LOOP):
                self._disk(bx, by, r, col(b))                      # the corner to the next segment

    @staticmethod
    def _disk(x: float, y: float, r: float, rgba: tuple[float, float, float, float]) -> None:
        GL.glColor4f(*rgba)
        GL.glBegin(GL.GL_TRIANGLE_FAN)
        GL.glVertex2f(x, y)
        for k in range(25):
            t = 2.0 * math.pi * k / 24
            GL.glVertex2f(x + r * math.cos(t), y + r * math.sin(t))
        GL.glEnd()

    def lines(self, color: int, vertices: Any) -> None:
        self._prim(GL.GL_LINES, vertices, color)

    def linesWithWidth(self, color: int, lineWidth: float, vertices: Any) -> None:
        self._prim(GL.GL_LINES, vertices, color, lineWidth)

    def linesStipple(self, color: int, vertices: Any, dashLength: float, lineWidth: float) -> None:
        self._prim(GL.GL_LINES, vertices, color, lineWidth, dashLength)

    def linesc(self, vertices: Any) -> None:
        self._prim(GL.GL_LINES, vertices)

    def linescWithWidth(self, lineWidth: float, vertices: Any) -> None:
        self._prim(GL.GL_LINES, vertices, None, lineWidth)

    def lineStrip(self, color: int, vertices: Any) -> None:
        self._prim(GL.GL_LINE_STRIP, vertices, color)

    def lineStripWithWidth(self, color: int, lineWidth: float, vertices: Any) -> None:
        self._prim(GL.GL_LINE_STRIP, vertices, color, lineWidth)

    def lineStripStipple(self, color: int, vertices: Any, dashLength: float, lineWidth: float) -> None:
        self._prim(GL.GL_LINE_STRIP, vertices, color, lineWidth, dashLength)

    def lineStripc(self, vertices: Any) -> None:
        self._prim(GL.GL_LINE_STRIP, vertices)

    def lineStripcWithWidth(self, lineWidth: float, vertices: Any) -> None:
        self._prim(GL.GL_LINE_STRIP, vertices, None, lineWidth)

    def lineLoop(self, color: int, vertices: Any) -> None:
        self._prim(GL.GL_LINE_LOOP, vertices, color)

    def lineLoopWithWidth(self, color: int, lineWidth: float, vertices: Any) -> None:
        self._prim(GL.GL_LINE_LOOP, vertices, color, lineWidth)

    def lineLoopStipple(self, color: int, vertices: Any, dashLength: float, lineWidth: float) -> None:
        self._prim(GL.GL_LINE_LOOP, vertices, color, lineWidth, dashLength)

    def lineLoopc(self, vertices: Any) -> None:
        self._prim(GL.GL_LINE_LOOP, vertices)

    def lineLoopcWithWidth(self, lineWidth: float, vertices: Any) -> None:
        self._prim(GL.GL_LINE_LOOP, vertices, None, lineWidth)

    def polygon(self, color: int, vertices: Any) -> None:
        self._prim(GL.GL_POLYGON, vertices, color)               # (convex polygons drawn exactly)

    def polygonc(self, vertices: Any) -> None:
        self._prim(GL.GL_POLYGON, vertices)

    def quadstrip(self, color: int, vertices: Any) -> None:
        self._prim(GL.GL_QUAD_STRIP, vertices, color)

    def quadstripc(self, vertices: Any) -> None:
        self._prim(GL.GL_QUAD_STRIP, vertices)

    def _apply_scissor(self) -> None:
        rect = self._scissor[-1]
        if rect is None:
            GL.glDisable(GL.GL_SCISSOR_TEST)
        else:
            GL.glEnable(GL.GL_SCISSOR_TEST)
            GL.glScissor(*rect)

    def scissorPush(self) -> None:
        self._scissor.append(self._scissor[-1])

    def scissorPop(self) -> None:
        if len(self._scissor) > 1:
            self._scissor.pop()
        self._apply_scissor()

    def _scissor_rect(self, left: float, top: float, right: float, bottom: float) -> tuple[int, int, int, int]:
        """Panel coordinates, through the transform in force (as X-Plane's) -> GL pixels (x, y, w, h)."""
        win = self.run.current if self.run else None
        fx, fy = win.fb_scale if win is not None else (1.0, 1.0)
        (x1, y1), (x2, y2) = self._xy(left, top), self._xy(right, bottom)
        lx, rx, by, ty = min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2)
        return int(lx * fx), int(by * fy), max(0, int((rx - lx) * fx + 0.5)), max(0, int((ty - by) * fy + 0.5))

    def scissorSet(self, left: int, top: int, right: int, bottom: int) -> None:
        self._scissor[-1] = self._scissor_rect(left, top, right, bottom)
        self._apply_scissor()

    def scissorIntersect(self, left: int, top: int, right: int, bottom: int) -> None:
        x, y, w, h = self._scissor_rect(left, top, right, bottom)
        cur = self._scissor[-1]
        if cur is not None:
            cx, cy, cw, ch = cur
            nx, ny = max(x, cx), max(y, cy)
            w, h, x, y = max(0, min(x + w, cx + cw) - nx), max(0, min(y + h, cy + ch) - ny), nx, ny
        self._scissor[-1] = (x, y, w, h)
        self._apply_scissor()

    def _panel_begin(self, left: float = 0.0, bottom: float = 0.0) -> None:
        """Before a panel window's draw callback: a fresh transform and scissor. left, bottom: the window's
        place, as getWindowGeometry() gives it -- the code draws in those (X-Plane's) coordinates, and this
        transform takes them to the window's own GL space."""
        self._mat = [(1.0, 0.0, 0.0, 1.0, -left, -bottom)]
        self._xform = [(-left, -bottom, 1.0, 1.0)]
        self._scissor = [None]
        self._line_cap = self.LineCapButt                      # (as X-Plane: each drawing callback starts butt)
        GL.glDisable(GL.GL_SCISSOR_TEST)

    def _panel_end(self) -> None:
        """After a panel window's draw callback: the identity transform again -- other windows (the xp_imgui
        ones, drawn with these calls too) draw in their own space, without this window's offset."""
        self._mat = [(1.0, 0.0, 0.0, 1.0, 0.0, 0.0)]
        self._xform = [(0.0, 0.0, 1.0, 1.0)]
        self._scissor = [None]
        GL.glDisable(GL.GL_SCISSOR_TEST)
        GL.glDisable(GL.GL_LINE_STIPPLE)

    # fonts: Pillow renders each string (cached) into a texture, drawn tinted
    def createFont(self, charset: int = 0) -> int:
        handle = self._next_handle
        self._next_handle += 1
        self._fonts[handle] = []
        return handle

    def destroyFont(self, font: int) -> None:
        self._fonts.pop(font, None)

    def fontAddFace(self, font: int, ttf_path: str) -> int:
        """A relative ttf_path is from the X-Plane folder, as in X-Plane (its working directory) -- not from
        wherever the standalone was started. 1: added; 0: no such font, or no such file."""
        if not os.path.isabs(ttf_path):
            ttf_path = os.path.join(XPLANE, ttf_path)
        if font in self._fonts and os.path.exists(ttf_path):
            self._fonts[font].append(ttf_path)
            return 1
        return 0

    def _pil_font(self, font: int, size: float) -> Any:
        from PIL import ImageFont                    # pylint: disable=import-outside-toplevel
        faces = self._fonts.get(font) or []
        return ImageFont.truetype(faces[0], max(1, int(round(size)))) if faces else None

    def fontGetMetrics(self, font: int, fontSize: float) -> tuple[float, float, float]:
        f = self._pil_font(font, fontSize)
        if f is None:
            return (fontSize, fontSize * 0.8, fontSize * 0.2)
        ascent, descent = f.getmetrics()
        return (float(ascent + descent), float(ascent), float(descent))

    def fontMeasureString(self, font: int, fontSize: float, string: str) -> float:
        f = self._pil_font(font, fontSize)
        return float(f.getlength(string)) if f is not None else 0.0

    def fontFitForward(self, font: int, fontSize: float, string: str, width: float) -> int:
        """How many characters from the start fit within width (the longest prefix that does)."""
        lo, hi = 0, len(string)                      # (widths grow with length: a binary search)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.fontMeasureString(font, fontSize, string[:mid]) <= width:
                lo = mid
            else:
                hi = mid - 1
        return lo

    def fontFitReverse(self, font: int, fontSize: float, string: str, width: float) -> int:
        """How many leading characters to skip so the rest (string[index:]) fits within width: 0, it all fits;
        len(string), nothing does."""
        lo, hi = 0, len(string)                      # (the smallest index whose tail fits)
        while lo < hi:
            mid = (lo + hi) // 2
            if self.fontMeasureString(font, fontSize, string[mid:]) <= width:
                hi = mid
            else:
                lo = mid + 1
        return lo

    def fontGetLineCount(self, font: int, fontSize: float, string: str, width: float) -> int:
        """How many lines string takes word-wrapped to width -- as fontDrawStringWordWrapped() breaks it."""
        lines, line = 0, ""
        for word in string.split():
            trial = f"{line} {word}".strip()
            if line and self.fontMeasureString(font, fontSize, trial) > width:
                lines += 1
                line = word
            else:
                line = trial
        return lines + (1 if line else 0)

    def _text_texture(self, font: int, size: float, string: str) -> Optional[tuple]:
        """(GL texture, x0, y0, x1, y1 -- the ink box, relative to the baseline start, in points; advance)."""
        win = self.run.current if self.run else None
        scale = win.fb_scale[0] if win is not None else 1.0
        key = (font, round(size, 2), string, scale)
        if key in self._text_cache:
            return self._text_cache[key]
        from PIL import Image, ImageDraw             # pylint: disable=import-outside-toplevel
        f = self._pil_font(font, size * scale)       # (rendered at the framebuffer's resolution)
        if f is None or not string:
            return None
        x0, y0, x1, y1 = f.getbbox(string, anchor="ls")
        w, h = max(1, x1 - x0), max(1, y1 - y0)
        img = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        ImageDraw.Draw(img).text((-x0, -y0), string, font=f, fill=(255, 255, 255, 255), anchor="ls")
        tex = int(GL.glGenTextures(1))
        GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
        for prm, val in ((GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR), (GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR),
                         (GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE), (GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)):
            GL.glTexParameteri(GL.GL_TEXTURE_2D, prm, val)
        GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA, w, h, 0, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, img.tobytes())
        if len(self._text_cache) > 512:              # (a bounded cache: drop the oldest)
            old = self._text_cache.pop(next(iter(self._text_cache)))
            GL.glDeleteTextures(1, [old[0]])
        entry = (tex, x0 / scale, y0 / scale, x1 / scale, y1 / scale, f.getlength(string) / scale)
        self._text_cache[key] = entry
        return entry

    def fontDrawString(self, font: int, color: int, fontSize: float, x: float, y: float, string: str,
                       justification: int = 0) -> None:
        t = self._text_texture(font, fontSize, string)
        if t is None:
            return
        tex, x0, y0, x1, y1, advance = t
        if justification == self.JustCenter:
            x -= advance / 2
        elif justification == self.JustRight:
            x -= advance
        # (PIL's y is down: y0 < 0 is above the baseline; panel y is up)
        corners = ((x + x0, y - y0, 0.0, 0.0), (x + x1, y - y0, 1.0, 0.0),
                   (x + x1, y - y1, 1.0, 1.0), (x + x0, y - y1, 0.0, 1.0))
        GL.glEnable(GL.GL_TEXTURE_2D)
        GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glColor4f(*self._rgba(color))
        GL.glBegin(GL.GL_QUADS)
        for cx, cy, u, v in corners:
            GL.glTexCoord2f(u, v)
            GL.glVertex2f(*self._xy(cx, cy))
        GL.glEnd()
        GL.glDisable(GL.GL_TEXTURE_2D)

    def fontDrawStringRotated(self, font: int, color: int, fontSize: float, x: float, y: float, string: str,
                              angle: float, justification: int = 0) -> None:
        self.transformPush()
        self.transformRotate(x, y, -angle)           # (this one's angle is positive clockwise)
        self.fontDrawString(font, color, fontSize, x, y, string, justification)
        self.transformPop()

    def fontDrawStringFixedSpacing(self, font: int, color: int, fontSize: float, x: float, y: float, string: str,
                                   fixedSpacing: int, justification: int = 0) -> None:
        total = fixedSpacing * len(string)
        x -= total / 2 if justification == self.JustCenter else total if justification == self.JustRight else 0
        for i, ch in enumerate(string):
            self.fontDrawString(font, color, fontSize, x + i * fixedSpacing + fixedSpacing / 2, y, ch, self.JustCenter)

    def fontDrawStringWordWrapped(self, font: int, color: int, fontSize: float, x: float, y: float, string: str,
                                  wrapWidth: int, justification: int = 0) -> None:
        line_h = self.fontGetMetrics(font, fontSize)[0]
        line = ""
        for word in string.split():
            trial = f"{line} {word}".strip()
            if line and self.fontMeasureString(font, fontSize, trial) > wrapWidth:
                self.fontDrawString(font, color, fontSize, x, y, line, justification)
                y -= line_h
                line = word
            else:
                line = trial
        if line:
            self.fontDrawString(font, color, fontSize, x, y, line, justification)

    def _builtin_font(self, fontID: int) -> tuple[int, float]:
        """(our font handle, size) standing in for X-Plane's built-in font fontID (see BUILTIN_FONTS)."""
        fontID = fontID if fontID in self.BUILTIN_FONTS else self.Font_Basic
        if fontID not in self._builtin_fonts:
            paths, size = self.BUILTIN_FONTS[fontID]
            handle = self.createFont()
            for path in paths:
                if self.fontAddFace(handle, path):           # (the first that exists)
                    break
            self._builtin_fonts[fontID] = (handle, size)
        return self._builtin_fonts[fontID]

    def drawString(self, rgb: Any = (1.0, 1.0, 1.0), x: int = 0, y: int = 0, value: str = "",
                   wordWrapWidth: Optional[int] = None, fontID: int = 18) -> None:
        """XPLMDrawString: value with (x, y) its lower-left -- the baseline is the font's descent above it -- in
        the draw callback's (X-Plane's) coordinates; wrapped onto lines below if wordWrapWidth is given."""
        font, size = self._builtin_font(fontID)
        color = self.makeColor(*list(rgb)[:3], 1.0)
        baseline = y + self.fontGetMetrics(font, size)[2]
        if wordWrapWidth:
            self.fontDrawStringWordWrapped(font, color, size, x, baseline, str(value), int(wordWrapWidth))
        else:
            self.fontDrawString(font, color, size, x, baseline, str(value))

    def measureString(self, fontID: int, string: str) -> float:
        """XPLMMeasureString: string's width in fontID (our stand-in for it: see BUILTIN_FONTS)."""
        font, size = self._builtin_font(fontID)
        return self.fontMeasureString(font, size, str(string))

    def getFontDimensions(self, fontID: int) -> tuple[int, int, int]:
        """XPLMGetFontDimensions: (character width, height, digitsOnly) -- a fixed-width font's advance, a
        proportional one's average over letters and digits (as X-Plane: "hopefully average"); the line height;
        0: every character, not only digits."""
        font, size = self._builtin_font(fontID)
        sample = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        width = self.fontMeasureString(font, size, sample) / len(sample)
        return int(round(width)), int(round(self.fontGetMetrics(font, size)[0])), 0

    # ---- texture atlas (images, baked, drawn) and texture sources (the simulator's live textures) ----
    # An atlas here is a list of images, one GL texture each once baked (no packing: a fake needs none). Images are
    # uploaded bottom row first, so (s, t) = (0, 0) is an image's bottom-left -- as textureAtlasDrawScaled()'s pivot.

    @staticmethod
    def _upload_rgba(img: Any) -> int:
        """A PIL RGBA image -> a GL texture, bottom row first."""
        from PIL import Image                        # pylint: disable=import-outside-toplevel
        img = img.convert("RGBA").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        tex = int(GL.glGenTextures(1))
        GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
        for prm, val in ((GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR), (GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR),
                         (GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE), (GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)):
            GL.glTexParameteri(GL.GL_TEXTURE_2D, prm, val)
        GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA, img.width, img.height, 0, GL.GL_RGBA,
                        GL.GL_UNSIGNED_BYTE, img.tobytes())
        return tex

    def _textured(self, tex: int, tint: int, mode: int, vertices: Any) -> None:
        """vertices (x, y, s, t), panel coordinates through the current transform, drawn with tex tinted by tint."""
        GL.glEnable(GL.GL_TEXTURE_2D)
        GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glColor4f(*self._rgba(tint))
        GL.glBegin(mode)
        for x, y, s, t in vertices:
            GL.glTexCoord2f(s, t)
            GL.glVertex2f(*self._xy(x, y))
        GL.glEnd()
        GL.glDisable(GL.GL_TEXTURE_2D)

    def _quad(self, tex: int, tint: int, left: float, top: float, right: float, bottom: float,
              s0: float = 0.0, t0: float = 0.0, s1: float = 1.0, t1: float = 1.0) -> None:
        self._textured(tex, tint, GL.GL_QUADS, ((left, bottom, s0, t0), (right, bottom, s1, t0),
                                                (right, top, s1, t1), (left, top, s0, t1)))

    def createTextureAtlas(self) -> int:
        handle = self._next_handle
        self._next_handle += 1
        self._atlases[handle] = {"images": [], "textures": [], "baked": False}
        return handle

    def destroyTextureAtlas(self, atlas: int) -> None:
        a = self._atlases.pop(atlas, None)
        if a and a["textures"]:
            GL.glDeleteTextures(a["textures"])

    def _atlas(self, atlas: int, adding: bool = False) -> dict:
        a = self._atlases.get(atlas)
        if a is None:
            raise ValueError(f"not a texture atlas: {atlas!r} (createTextureAtlas())")
        if adding and a["baked"]:
            raise RuntimeError("texture atlas already baked: no more images may be added")
        return a

    def _atlas_add(self, atlas: int, img: Any, cellsX: int, cellsY: int) -> int:
        """Add img (cut into cellsX x cellsY cells, numbered from the top-left, row by row); -> the first index."""
        a = self._atlas(atlas, adding=True)
        first = len(a["images"])
        cw, ch = img.width // max(1, cellsX), img.height // max(1, cellsY)
        for y in range(max(1, cellsY)):
            for x in range(max(1, cellsX)):
                a["images"].append(img.crop((x * cw, y * ch, (x + 1) * cw, (y + 1) * ch)))
        return first

    def textureAtlasAddImageFileSet(self, atlas: int, imageFilePath: str, cellsX: int, cellsY: int) -> int:
        """A relative path is from the X-Plane folder (as fontAddFace()). A file that cannot be read: -1."""
        from PIL import Image                        # pylint: disable=import-outside-toplevel
        path = imageFilePath if os.path.isabs(imageFilePath) else os.path.join(XPLANE, imageFilePath)
        self._atlas(atlas, adding=True)
        try:
            img = Image.open(path).convert("RGBA")
        except OSError as e:
            print(f"[fake_xp] textureAtlasAddImageFile: cannot read {path}: {e}")
            return -1
        return self._atlas_add(atlas, img, cellsX, cellsY)

    def textureAtlasAddImageFile(self, atlas: int, imageFilePath: str) -> int:
        return self.textureAtlasAddImageFileSet(atlas, imageFilePath, 1, 1)

    def textureAtlasAddImageSet(self, atlas: int, image: bytes, width: int, height: int, cellsX: int,
                                cellsY: int) -> int:
        """image: RGBA, 4 bytes a pixel, rows top to bottom -- at least width * height * 4 bytes."""
        from PIL import Image                        # pylint: disable=import-outside-toplevel
        need = width * height * 4
        data = bytes(image)
        if len(data) < need:
            raise ValueError(f"image holds {len(data)} bytes, needs width * height * 4 = {need}")
        return self._atlas_add(atlas, Image.frombytes("RGBA", (width, height), data[:need]), cellsX, cellsY)

    def textureAtlasAddImage(self, atlas: int, image: bytes, width: int, height: int) -> int:
        return self.textureAtlasAddImageSet(atlas, image, width, height, 1, 1)

    def textureAtlasBake(self, atlas: int) -> None:
        a = self._atlas(atlas)
        if not a["baked"]:
            a["textures"] = [self._upload_rgba(img) for img in a["images"]]
            a["baked"] = True

    def textureAtlasGetImageWidth(self, atlas: int, imageIndex: int = 0) -> int:
        return self._atlas(atlas)["images"][imageIndex].width

    def textureAtlasGetImageHeight(self, atlas: int, imageIndex: int = 0) -> int:
        return self._atlas(atlas)["images"][imageIndex].height

    def _atlas_image(self, atlas: int, imageIndex: int) -> Optional[tuple[int, int, int]]:
        """(GL texture, width, height) of a baked atlas's image; None (draw nothing) before it is baked."""
        a = self._atlas(atlas)
        if not a["baked"]:
            return None
        img = a["images"][imageIndex]
        return a["textures"][imageIndex], img.width, img.height

    # Defaults as the wrapper's (panel_graphics_texture.cpp): a NaN position or size is the image's -- so,
    # with none given, the image is drawn at its native size with its bottom-left at the origin.
    def textureAtlasDrawAt(self, atlas: int, imageIndex: int = 0, tintColor: int = 0xFFFFFFFF, x: float = math.nan,
                           y: float = math.nan) -> None:
        """Native size, its top-left at (x, y): x 0, y the image's height unless given."""
        im = self._atlas_image(atlas, imageIndex)
        if im is not None:
            tex, w, h = im
            x = 0.0 if math.isnan(x) else x
            y = float(h) if math.isnan(y) else y
            self._quad(tex, tintColor, x, y, x + w, y - h)

    def textureAtlasDrawIn(self, atlas: int, imageIndex: int = 0, tintColor: int = 0xFFFFFFFF, left: float = 0.0,
                           top: float = math.nan, right: float = math.nan, bottom: float = 0.0) -> None:
        """Stretched (or squeezed) to fill the rectangle: top, right the image's height, width unless given."""
        im = self._atlas_image(atlas, imageIndex)
        if im is not None:
            tex, w, h = im
            top = float(h) if math.isnan(top) else top
            right = float(w) if math.isnan(right) else right
            self._quad(tex, tintColor, left, top, right, bottom)

    STRETCH_CORNER = 1.0 / 3.0                   # 9-slice corners: this much of the image's width / height (a guess)

    def textureAtlasDrawStretched(self, atlas: int, imageIndex: int = 0, tintColor: int = 0xFFFFFFFF, left: float = 0.0,
                                  top: float = math.nan, right: float = math.nan, bottom: float = 0.0) -> None:
        """9-slice: the corners at their native size, the edges stretched along one axis, the center along both.
        X-Plane does not say how big the corners are: STRETCH_CORNER of the image here."""
        im = self._atlas_image(atlas, imageIndex)
        if im is None:
            return
        tex, w, h = im
        top = float(h) if math.isnan(top) else top
        right = float(w) if math.isnan(right) else right
        cw = min(w * self.STRETCH_CORNER, abs(right - left) / 2)     # (a small rectangle: corners share it)
        ch = min(h * self.STRETCH_CORNER, abs(top - bottom) / 2)
        xs = (left, left + cw, right - cw, right)
        ys = (top, top - ch, bottom + ch, bottom)
        ss = (0.0, self.STRETCH_CORNER, 1.0 - self.STRETCH_CORNER, 1.0)
        ts = (1.0, 1.0 - self.STRETCH_CORNER, self.STRETCH_CORNER, 0.0)
        for i in range(3):
            for j in range(3):
                self._quad(tex, tintColor, xs[i], ys[j], xs[i + 1], ys[j + 1], ss[i], ts[j + 1], ss[i + 1], ts[j])

    def textureAtlasDrawScaled(self, atlas: int, imageIndex: int = 0, tintColor: int = 0xFFFFFFFF,
                               xPanel: float = math.nan, yPanel: float = math.nan, xAtlas: float = math.nan,
                               yAtlas: float = math.nan, xScale: float = 1.0, yScale: float = 1.0,
                               rotateCW: float = 0.0) -> None:
        """The image's pivot (xAtlas, yAtlas -- from its bottom-left) at (xPanel, yPanel), scaled, then rotated
        rotateCW degrees clockwise about it."""
        im = self._atlas_image(atlas, imageIndex)
        if im is None:
            return
        tex, w, h = im
        xPanel = w / 2.0 if math.isnan(xPanel) else xPanel       # (unless given: the image's middle, on its middle)
        yPanel = h / 2.0 if math.isnan(yPanel) else yPanel
        xAtlas = w / 2.0 if math.isnan(xAtlas) else xAtlas
        yAtlas = h / 2.0 if math.isnan(yAtlas) else yAtlas
        r = math.radians(rotateCW)
        cs, sn = math.cos(r), math.sin(r)

        def place(px: float, py: float) -> tuple[float, float]:
            x, y = (px - xAtlas) * xScale, (py - yAtlas) * yScale
            return xPanel + x * cs + y * sn, yPanel - x * sn + y * cs      # (clockwise)
        corners = ((0, 0, 0.0, 0.0), (w, 0, 1.0, 0.0), (w, h, 1.0, 1.0), (0, h, 0.0, 1.0))
        self._textured(tex, tintColor, GL.GL_QUADS, [(*place(px, py), s, t) for px, py, s, t in corners])

    def textureAtlasDrawMesh(self, atlas: int, imageIndex: int = 0, tintColor: int = 0xFFFFFFFF,
                             vertices: Any = None) -> None:
        """A triangle strip of (x, y, s, t): s, t from 0 to 1 within the image, (0, 0) its bottom-left. None (the
        default): the whole image at its native size, its bottom-left at the origin (as the wrapper's)."""
        if vertices is not None and len(vertices) < 3:
            raise ValueError("textureAtlasDrawMesh: at least 3 vertices are required")
        im = self._atlas_image(atlas, imageIndex)
        if im is not None:
            tex, w, h = im
            if vertices is None:
                vertices = ((0.0, 0.0, 0.0, 0.0), (0.0, h, 0.0, 1.0), (w, 0.0, 1.0, 0.0), (w, h, 1.0, 1.0))
            self._textured(tex, tintColor, GL.GL_TRIANGLE_STRIP, vertices)

    def _source_texture(self, tex: int) -> Optional[int]:
        """A texture source's GL texture: the weather radar's is getTexture()'s capture; any other, none (as an
        aircraft without that hardware: the call is skipped)."""
        if tex in (self.Texture_WeatherRadar1, self.Texture_WeatherRadar2):
            return self.getTexture(self.Tex_Radar_Pilot)
        return None

    def textureSourceDrawIn(self, tex: int = 0, tintColor: int = 0xFFFFFFFF, left: int = 0, top: int = 0, right: int = 0,
                            bottom: int = 0) -> None:
        gl_tex = self._source_texture(tex)
        if gl_tex is not None:
            self._quad(gl_tex, tintColor, left, top, right, bottom)

    def textureSourceDrawMesh(self, tex: int = 0, tintColor: int = 0xFFFFFFFF, vertices: Any = None) -> None:
        if vertices is None:
            raise ValueError("textureSourceDrawMesh vertices not provided")        # (as the wrapper)
        if len(vertices) < 3:
            raise ValueError("textureSourceDrawMesh: at least 3 vertices are required")
        gl_tex = self._source_texture(tex)
        if gl_tex is not None:
            self._textured(gl_tex, tintColor, GL.GL_TRIANGLE_STRIP, vertices)

    # ---- retained drawing: panel-graphics calls recorded, replayed by drawRetained() ----
    # While recording, each of these is shadowed (an instance attribute) by a recorder: the call is kept, not drawn.
    # Replayed, they run as usual -- under whatever transform and scissor are current then.
    RETAINABLE = ("drawCalls", "fontDrawString", "fontDrawStringFixedSpacing", "fontDrawStringRotated",
                  "fontDrawStringWordWrapped", "lineLoop", "lineLoopStipple", "lineLoopWithWidth", "lineLoopc",
                  "lineLoopcWithWidth", "lineStrip", "lineStripStipple", "lineStripWithWidth", "lineStripc",
                  "lineStripcWithWidth", "lines", "linesStipple", "linesWithWidth", "linesc", "linescWithWidth",
                  "polygon", "polygonc", "quadstrip", "quadstripc", "scissorIntersect", "scissorPop", "scissorPush",
                  "scissorSet", "setLineCap", "transformPop", "transformPush", "transformRotate", "transformScale",
                  "transformTranslate", "textureAtlasDrawAt", "textureAtlasDrawIn", "textureAtlasDrawStretched",
                  "textureAtlasDrawScaled", "textureAtlasDrawMesh", "textureSourceDrawIn", "textureSourceDrawMesh")

    def beginRetainedDrawing(self) -> None:
        if self._recording is not None:
            raise RuntimeError("beginRetainedDrawing: already recording (recording sessions must not be nested)")
        calls: list = []
        self._recording = calls
        for name in self.RETAINABLE:
            def record(*args: Any, _name: str = name, **kwargs: Any) -> None:
                calls.append((_name, args, kwargs))
            self.__dict__[name] = record

    def endRetainedDrawing(self) -> int:
        if self._recording is None:
            raise RuntimeError("endRetainedDrawing: not recording (call beginRetainedDrawing first)")
        for name in self.RETAINABLE:
            self.__dict__.pop(name, None)
        handle = self._next_handle
        self._next_handle += 1
        self._retained[handle] = self._recording
        self._recording = None
        return handle

    def drawRetained(self, drawing: int) -> None:
        for name, args, kwargs in self._retained.get(drawing, ()):
            getattr(self, name)(*args, **kwargs)

    def destroyRetainedDrawing(self, drawing: int) -> None:
        self._retained.pop(drawing, None)

    @contextmanager
    def retainedDrawing(self):
        """As xp.retainedDrawing(): records the with-block's drawing; yields a Retained, its handle set on exit."""
        holder = Retained(self)
        self.beginRetainedDrawing()
        try:
            yield holder
        except BaseException:
            self.destroyRetainedDrawing(self.endRetainedDrawing())
            raise
        holder.handle = self.endRetainedDrawing()

    def drawCalls(self, vertices: Any, indices: Any, drawCalls: Any, indexSize: int = 2) -> None:
        """XPLMDrawCalls: textured, indexed triangles in panel coordinates under the current transform."""
        win = self.run.current if self.run else None
        if win is None:
            return
        tx, ty, sx, sy = self._xform[-1]
        vtx = (ctypes.c_char * len(vertices)).from_buffer_copy(vertices)
        idx = (ctypes.c_char * len(indices)).from_buffer_copy(indices)
        gltype = GL.GL_UNSIGNED_SHORT if indexSize == 2 else GL.GL_UNSIGNED_INT
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPushMatrix()
        GL.glTranslatef(tx, ty, 0.0)
        GL.glScalef(sx, sy, 1.0)
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glDisable(GL.GL_CULL_FACE)
        GL.glDisable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_SCISSOR_TEST)
        GL.glEnableClientState(GL.GL_VERTEX_ARRAY)
        GL.glEnableClientState(GL.GL_TEXTURE_COORD_ARRAY)
        GL.glEnableClientState(GL.GL_COLOR_ARRAY)
        base = ctypes.addressof(vtx)
        fx, fy = win.fb_scale
        for tex, scissor, idx_offset, count, vtx_offset in drawCalls:
            v = base + vtx_offset * 20
            GL.glVertexPointer(2, GL.GL_FLOAT, 20, ctypes.c_void_p(v))
            GL.glTexCoordPointer(2, GL.GL_FLOAT, 20, ctypes.c_void_p(v + 8))
            GL.glColorPointer(4, GL.GL_UNSIGNED_BYTE, 20, ctypes.c_void_p(v + 16))
            gl_id = self._textures.get(tex) if tex is not None else None
            if gl_id:
                GL.glEnable(GL.GL_TEXTURE_2D)
                GL.glBindTexture(GL.GL_TEXTURE_2D, gl_id)
            else:
                GL.glDisable(GL.GL_TEXTURE_2D)
            x1, y1, x2, y2 = scissor                     # panel space under the transform -> GL window pixels
            px1, py1, px2, py2 = tx + sx * x1, ty + sy * y1, tx + sx * x2, ty + sy * y2
            l, r, b, t = min(px1, px2), max(px1, px2), min(py1, py2), max(py1, py2)
            GL.glScissor(int(l * fx), int(b * fy), max(0, int((r - l) * fx + 0.5)), max(0, int((t - b) * fy + 0.5)))
            GL.glDrawElements(GL.GL_TRIANGLES, count, gltype, ctypes.c_void_p(ctypes.addressof(idx) + idx_offset * indexSize))
        GL.glDisableClientState(GL.GL_COLOR_ARRAY)
        GL.glDisableClientState(GL.GL_TEXTURE_COORD_ARRAY)
        GL.glDisableClientState(GL.GL_VERTEX_ARRAY)
        GL.glDisable(GL.GL_SCISSOR_TEST)
        GL.glDisable(GL.GL_TEXTURE_2D)
        GL.glPopMatrix()


class Retained:
    """As xp.Retained: holds a retained-drawing handle; empty until the with-block exits."""
    __slots__ = ("handle", "_xp")

    def __init__(self, xp: "FakeXP") -> None:
        self.handle: Optional[int] = None
        self._xp = xp

    def draw(self) -> None:
        if self.handle is not None:
            self._xp.drawRetained(self.handle)

    def destroy(self) -> None:
        if self.handle is not None:
            self._xp.destroyRetainedDrawing(self.handle)
            self.handle = None


XP = FakeXP()
XP.Retained = Retained                                   # (xp.Retained, as the real module has it)
sys.modules["XPPython3.xp"] = XP                         # installed: what `from XPPython3 import xp` now finds
XPPython3.xp = XP                                        # type: ignore[attr-defined]
