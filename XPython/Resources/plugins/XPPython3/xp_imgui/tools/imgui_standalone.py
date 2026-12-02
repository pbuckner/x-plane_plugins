#!/usr/bin/env python3
"""imgui_standalone -- run xp_imgui windows (XPPython3's ImGui + ImGee, or any plugin's draw class) in a
desktop window, without X-Plane.

    tools/imgui_standalone.py dashboard            PI_ImguiImGeeDashboard's Dashboard
    tools/imgui_standalone.py showcase             ImGee's showcase (ShowImGeeDemoContent)
    tools/imgui_standalone.py luigee               PI_ImguiLuiGeeXPPython3's Demo (its User Guide opens a 2nd window)
    tools/imgui_standalone.py imgee                PI_ImguiImGee's demo
    tools/imgui_standalone.py imgui-canvas         I_PI_Devel's ImGui Canvas (live drawing) editor and display windows
    tools/imgui_standalone.py panel-canvas         I_PI_Devel's Panel Canvas: the same, drawing with panel graphics
                                                   (the common calls emulated with OpenGL: see FakeXP)
    tools/imgui_standalone.py opengl-canvas        I_PI_Devel's OpenGL Canvas: the same, drawing with OpenGL (GL, xpgl)
    tools/imgui_standalone.py console              I_PI_Devel's Console (Python interpreter) window
    tools/imgui_standalone.py imgui-demo           Dear ImGui's own demo window
    tools/imgui_standalone.py PI_Foo.py:ClassName  any class with a draw(windowID, refCon) method; it is
                                                   constructed with theme= (and open_guide=) when it takes them.
                                                   A file inside a plugin folder (PI_Foo/PI_Foo.py,
                                                   PI_Foo/sub/mod.py) is imported as part of that package,
                                                   so its relative imports work

Options:
    --gl                 the OpenGL renderer (xprenderer_bundle) instead of panel graphics (pgrenderer_bundle,
                         the default, as in the plugins); in both, the xp.* calls they make are done here with OpenGL
    --size WxH           window size in points (default: the app's own)
    --theme NAME         initial theme, by THEME_NAMES prefix (Charcoal, Rusty, "Paper Light", ...)
    --x1                 render at 1x, as X-Plane does, rather than at the display's backing scale (Retina 2x)
    --exec CODE          Python run once before the first frame, with `app` (the draw object), `host`, `imgui`
                         and `run` in scope, e.g. --exec "app.first_run_about = False; app.goto_tab = 'Knobs & Dials'"
    --frames N           stop after N frames
    --screenshot FILE    with --frames: save the last frame as a PNG (at the framebuffer's resolution), then exit
    --hidden             do not show the window (for --screenshot runs)
    --font-size PX       default font size (default 16, or the app's own)

It runs under XPPython3's own Python (Resources/plugins/XPPython3/mac_x64/python3.12/...), so it sees the
modules installed with XPPython3 (PyOpenGL, Pillow ...); started with another Python it re-executes itself
under that one. The window comes from GLFW, through the libglfw that the glfw package ships (pip install glfw,
into XPPython3's Python).

X-Plane itself is replaced by a small fake `xp` module: the window's geometry, textures, graphics state,
panel-graphics transforms and drawCalls are real (OpenGL); everything else (commands, menus, datarefs,
flight loops ...) is a stub that does nothing and returns None. Plugins' PythonInterface classes are not
used: only their draw objects.
"""
import argparse
import ctypes
import faulthandler
import importlib.util
import inspect
import math
import os
import sys
import time
import traceback
import types
from typing import Any, Callable, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
XP_IMGUI = os.path.dirname(HERE)                         # .../XPPython3/xp_imgui
XPPYTHON3 = os.path.dirname(XP_IMGUI)                    # .../XPPython3
PLUGINS = os.path.dirname(XPPYTHON3)                     # .../Resources/plugins
XPLANE = os.path.dirname(os.path.dirname(PLUGINS))       # the X-Plane folder (fonts, FlyWithLua docs)
PYTHON_PLUGINS = os.path.join(PLUGINS, "PythonPlugins")
BUNDLED_PYTHON = os.path.join(XPPYTHON3, "mac_x64", "python3.12", "Resources", "Python.app", "Contents", "MacOS",
                              "Python")


def _reexec_under_bundled_python() -> None:
    if os.environ.get("IMGUI_STANDALONE_ANY_PYTHON") or not os.path.exists(BUNDLED_PYTHON):
        return
    if os.path.realpath(sys.executable) == os.path.realpath(BUNDLED_PYTHON) or sys.prefix.startswith(
            os.path.join(XPPYTHON3, "mac_x64")):
        return
    os.execv(BUNDLED_PYTHON, [BUNDLED_PYTHON, os.path.abspath(__file__)] + sys.argv[1:])


_reexec_under_bundled_python()
faulthandler.enable()                                    # a native crash (segfault) prints the Python stack

for _p in (PYTHON_PLUGINS, XPPYTHON3, PLUGINS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import OpenGL                                            # noqa: E402  (after the path / interpreter setup)
OpenGL.ERROR_CHECKING = False
import OpenGL.GL as GL                                   # noqa: E402

# ---------------------------------------------------------------------------------------------------------
# GLFW, through ctypes on the libglfw that the `glfw` package (pyGLFW) ships
# ---------------------------------------------------------------------------------------------------------


def _load_glfw() -> ctypes.CDLL:
    """Our own handle on pyGLFW's libglfw (its own bindings are not used: ours are below)."""
    try:
        import glfw.library                              # pylint: disable=import-outside-toplevel
    except ImportError as e:
        raise SystemExit("imgui_standalone needs the glfw package (its libglfw): "
                         f"{sys.executable} -m pip install glfw") from e
    lib = getattr(glfw.library, "glfw", None)            # (the library pyGLFW chose for this platform)
    path = getattr(lib, "_name", None)
    if not path or not os.path.exists(path):
        raise RuntimeError(f"the glfw package found no libglfw ({path!r})")
    return ctypes.CDLL(path)


glfw = _load_glfw()
_W = ctypes.c_void_p
_D = ctypes.c_double
_I = ctypes.c_int
for _name, _res, _args in (
        ("glfwInit", _I, []), ("glfwTerminate", None, []), ("glfwWindowHint", None, [_I, _I]),
        ("glfwCreateWindow", _W, [_I, _I, ctypes.c_char_p, _W, _W]), ("glfwDestroyWindow", None, [_W]),
        ("glfwMakeContextCurrent", None, [_W]), ("glfwGetCurrentContext", _W, []), ("glfwSwapInterval", None, [_I]), ("glfwSwapBuffers", None, [_W]),
        ("glfwPollEvents", None, []), ("glfwWaitEventsTimeout", None, [_D]),
        ("glfwWindowShouldClose", _I, [_W]), ("glfwSetWindowShouldClose", None, [_W, _I]),
        ("glfwSetWindowTitle", None, [_W, ctypes.c_char_p]),
        ("glfwGetWindowSize", None, [_W, ctypes.POINTER(_I), ctypes.POINTER(_I)]),
        ("glfwSetWindowSize", None, [_W, _I, _I]),
        ("glfwGetWindowPos", None, [_W, ctypes.POINTER(_I), ctypes.POINTER(_I)]),
        ("glfwSetWindowPos", None, [_W, _I, _I]),
        ("glfwGetFramebufferSize", None, [_W, ctypes.POINTER(_I), ctypes.POINTER(_I)]),
        ("glfwGetCursorPos", None, [_W, ctypes.POINTER(_D), ctypes.POINTER(_D)]),
        ("glfwGetMouseButton", _I, [_W, _I]), ("glfwGetKey", _I, [_W, _I]), ("glfwGetWindowAttrib", _I, [_W, _I]),
        ("glfwFocusWindow", None, [_W]), ("glfwShowWindow", None, [_W]),
        ("glfwCreateStandardCursor", _W, [_I]), ("glfwSetCursor", None, [_W, _W]),
        ("glfwGetPrimaryMonitor", _W, []),
        ("glfwGetMonitorWorkarea", None, [_W, ctypes.POINTER(_I), ctypes.POINTER(_I), ctypes.POINTER(_I),
                                          ctypes.POINTER(_I)]),
        ("glfwSetClipboardString", None, [_W, ctypes.c_char_p]), ("glfwGetClipboardString", ctypes.c_char_p, [_W]),
        ("glfwSetScrollCallback", _W, [_W, _W]), ("glfwSetCharCallback", _W, [_W, _W]),
        ("glfwSetKeyCallback", _W, [_W, _W]), ("glfwSetCursorEnterCallback", _W, [_W, _W])):
    _f = getattr(glfw, _name)
    _f.restype, _f.argtypes = _res, _args

GLFW_FOCUSED, GLFW_VISIBLE, GLFW_HOVERED = 0x20001, 0x20004, 0x2000B
GLFW_COCOA_RETINA_FRAMEBUFFER = 0x23001
GLFW_PRESS, GLFW_RELEASE, GLFW_REPEAT = 1, 0, 2
GLFW_MOD_SHIFT, GLFW_MOD_CONTROL, GLFW_MOD_ALT, GLFW_MOD_SUPER = 1, 2, 4, 8
ScrollFn = ctypes.CFUNCTYPE(None, _W, _D, _D)
CharFn = ctypes.CFUNCTYPE(None, _W, ctypes.c_uint)
KeyFn = ctypes.CFUNCTYPE(None, _W, _I, _I, _I, _I)
EnterFn = ctypes.CFUNCTYPE(None, _W, _I)


def _pair(fn: Callable, win: int, kind: Any = _I) -> tuple:
    a, b = kind(), kind()
    fn(win, ctypes.byref(a), ctypes.byref(b))
    return a.value, b.value


# ---------------------------------------------------------------------------------------------------------
# The fake xp module
# ---------------------------------------------------------------------------------------------------------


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

    def __init__(self) -> None:
        super().__init__("XPPython3.xp")
        self._consts: dict[str, _Stub] = {}
        self.run: Optional["Runner"] = None
        self._xform: list[tuple[float, float, float, float]] = [(0.0, 0.0, 1.0, 1.0)]   # (tx, ty, sx, sy)
        # Panel graphics (a StandalonePanelWindow's drawing): the full 2D transform -- rotation too --
        # x' = a*x + c*y + e, y' = b*x + d*y + f -- applied to vertices here; the scissor stack (GL pixels).
        self._mat: list[tuple[float, float, float, float, float, float]] = [(1.0, 0.0, 0.0, 1.0, 0.0, 0.0)]
        self._scissor: list[Optional[tuple[int, int, int, int]]] = [None]
        self._fonts: dict[int, list[str]] = {}
        self._text_cache: dict[tuple, tuple[int, int, int, float, float, float, float]] = {}
        self._textures: dict[int, int] = {}
        self._next_handle = 1

    def __dir__(self) -> list[str]:
        """The real xp's names (from XPPython3/xp.py), so completion (e.g. the canvas editors') lists
        them all -- not only the few defined here; the rest come from __getattr__ on demand."""
        names = set(super().__dir__())
        try:
            import ast  # pylint: disable=import-outside-toplevel
            path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "xp.py")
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
        return time.monotonic()

    def getScreenSize(self) -> tuple[int, int]:
        x, y, w, h = _I(), _I(), _I(), _I()
        glfw.glfwGetMonitorWorkarea(glfw.glfwGetPrimaryMonitor(), ctypes.byref(x), ctypes.byref(y), ctypes.byref(w),
                                    ctypes.byref(h))
        return (w.value or 1920), (h.value or 1080)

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

    def transformPush(self) -> None:
        self._xform.append(self._xform[-1])
        self._mat.append(self._mat[-1])

    def transformPop(self) -> None:
        if len(self._xform) > 1:
            self._xform.pop()
        if len(self._mat) > 1:
            self._mat.pop()

    def transformTranslate(self, x: float, y: float) -> None:
        tx, ty, sx, sy = self._xform[-1]
        self._xform[-1] = (tx + sx * x, ty + sy * y, sx, sy)
        a, b, c, d, e, f = self._mat[-1]
        self._mat[-1] = (a, b, c, d, a * x + c * y + e, b * x + d * y + f)

    def transformScale(self, x: float, y: float) -> None:
        tx, ty, sx, sy = self._xform[-1]
        self._xform[-1] = (tx, ty, sx * x, sy * y)
        a, b, c, d, e, f = self._mat[-1]
        self._mat[-1] = (a * x, b * x, c * y, d * y, e, f)

    def transformRotate(self, centerX: float, centerY: float, angle: float) -> None:
        """Degrees, positive counterclockwise (as XPLMTransformRotate), around (centerX, centerY)."""
        self.transformTranslate(centerX, centerY)
        r = math.radians(angle)
        cs, sn = math.cos(r), math.sin(r)
        a, b, c, d, e, f = self._mat[-1]
        self._mat[-1] = (a * cs + c * sn, b * cs + d * sn, -a * sn + c * cs, -b * sn + d * cs, e, f)
        self.transformTranslate(-centerX, -centerY)

    # ---- panel graphics (XPLMPanelGraphics), for a StandalonePanelWindow: the common calls, with OpenGL ----
    # Colors are packed ABGR (as xp.makeColor's). The less common calls (SVT, map, texture atlas, stencil,
    # touch, retained drawing) are the usual stubs: they do nothing.

    @staticmethod
    def makeColor(red: float, green: float, blue: float, alpha: float) -> int:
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

    def _panel_begin(self) -> None:
        """Before a panel window's draw callback: a fresh transform and scissor."""
        self._mat = [(1.0, 0.0, 0.0, 1.0, 0.0, 0.0)]
        self._xform = [(0.0, 0.0, 1.0, 1.0)]
        self._scissor = [None]
        GL.glDisable(GL.GL_SCISSOR_TEST)

    def _panel_end(self) -> None:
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
            GL.glDeleteTextures([old[0]])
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


XP = FakeXP()
import XPPython3                                         # noqa: E402  (its __init__ is empty)
sys.modules["XPPython3.xp"] = XP
XPPython3.xp = XP                                        # type: ignore[attr-defined]

from XPPython3.xp_imgui.host import ImguiHost            # noqa: E402  (needs the fake xp)

# ---------------------------------------------------------------------------------------------------------
# Host windows
# ---------------------------------------------------------------------------------------------------------


class StandaloneWindow(ImguiHost):
    """An ImguiHost in a GLFW window: what xp_imgui.Window is to an X-Plane window."""
    _next_id = 1

    def __init__(self, run: "Runner", draw: Callable, title: str, size: tuple[int, int], gl: bool,
                 font_path: Optional[str], font_size: float, theme: Any, x1: bool) -> None:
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
                         binding="xppython3", defaultFontPath=font_path, defaultFontSize=font_size, cursors=False,
                         theme=theme)
        self._imgui = self.adapter.imgui
        self._keymap = self._make_keymap()
        if not x1:                                       # render at the backing scale (fonts too, ImGui 1.92+)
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
            io.add_mouse_button_event(b, glfw.glfwGetMouseButton(self.handle, b) == GLFW_PRESS)
        if self._wheel[0] or self._wheel[1]:
            io.add_mouse_wheel_event(self._wheel[0], self._wheel[1])
            self._wheel = [0.0, 0.0]
        K = self._imgui.Key
        for key, action, mods in self._keys:
            io.add_key_event(K.mod_shift, bool(mods & GLFW_MOD_SHIFT))
            io.add_key_event(K.mod_ctrl, bool(mods & (GLFW_MOD_CONTROL | GLFW_MOD_SUPER)))   # Cmd acts as Ctrl
            io.add_key_event(K.mod_alt, bool(mods & GLFW_MOD_ALT))
            k = self._keymap.get(key)
            if k is not None and action in (GLFW_PRESS, GLFW_RELEASE):
                io.add_key_event(k, action == GLFW_PRESS)
        self._keys.clear()
        for c in self._chars:
            io.add_input_character(c)
        self._chars.clear()

    def update_cursor(self) -> None:
        """ImGui's requested cursor shape -> the OS cursor (instead of ImGui drawing one)."""
        shape = int(self._imgui.get_mouse_cursor())
        if shape == self._cursor_shape:
            return
        self._cursor_shape = shape
        M = self._imgui.MouseCursor_
        glfw_shape = {int(M.text_input): 0x36002, int(M.hand): 0x36004, int(M.resize_ew): 0x36005,
                      int(M.resize_ns): 0x36006, int(M.resize_all): 0x36009, int(M.not_allowed): 0x3600A}.get(shape)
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
        self.render_geometry = True
        if self.panel:
            XP._panel_begin()                            # pylint: disable=protected-access
        try:
            self.drawFunc(self.windowID, None)
        except Exception:  # pylint: disable=broad-except
            traceback.print_exc()
            self.stop = True
        finally:
            if self.panel:
                XP._panel_end()                          # pylint: disable=protected-access
            self.render_geometry = False


class Runner:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.hidden = bool(args.hidden)
        self.windows: list[StandaloneWindow] = []
        self.current: Optional[StandaloneWindow] = None
        self.share: Optional[int] = None
        self._cursors: dict[int, int] = {}
        self._reported_stops: set = set()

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
            win = StandaloneWindow(self, draw, title, size, a.gl, font_path or default_font(),
                                   font_size or a.font_size or 16, theme, a.x1)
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
            if win.handle == self.share:
                self.share = None if not self.windows else self.share
            if gl_ctx and gl_ctx != win.handle and current in self.windows:
                glfw.glfwMakeContextCurrent(gl_ctx)
                self.current = current

    def loop(self, frames: Optional[int], screenshot: Optional[str], before_first: Optional[Callable]) -> None:
        n = 0
        if before_first is not None:
            before_first()
        if self.windows and not self.hidden:
            # Started from a terminal, this process is not the active app: make it active and the window key,
            # so the first click goes to the window's content (and keys reach it) without a click on the title.
            glfw.glfwFocusWindow(self.windows[0].handle)
        while self.windows:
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
                    print(f"[imgui_standalone] window '{win.title}' stopped after an exception (see above)")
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
    print(f"[imgui_standalone] saved {path} ({fw} x {fh})")


def default_font() -> Optional[str]:
    for path in (os.path.join(XP_IMGUI, "imgee", "fonts", "Roboto-Regular.ttf"),
                 os.path.join(XPLANE, "Resources", "fonts", "DejaVuSans.ttf")):
        if os.path.exists(path):
            return path
    return None


# ---------------------------------------------------------------------------------------------------------
# Apps
# ---------------------------------------------------------------------------------------------------------


def find_plugin(path: str) -> str:
    """path as given, else in PythonPlugins, PythonPlugins/disabled, PythonPlugins/samples or XPPython3 (its
    internal plugins: I_PI_*)."""
    if os.path.isabs(path) or os.path.exists(path):
        return path
    for d in (PYTHON_PLUGINS, os.path.join(PYTHON_PLUGINS, "disabled"), os.path.join(PYTHON_PLUGINS, "samples"),
              XPPYTHON3):
        if os.path.exists(os.path.join(d, path)):
            return os.path.join(d, path)
    raise SystemExit(f"cannot find {path} (looked in PythonPlugins, PythonPlugins/disabled, PythonPlugins/samples, "
                     "XPPython3)")


def load_plugin_module(path: str) -> types.ModuleType:
    path = os.path.abspath(find_plugin(path))
    # In a plugin folder (PythonPlugins/PI_Foo/..., or an internal one, XPPython3/I_PI_Foo/...): import it as a
    # package module, as XPPython3 does (there, as PythonPlugins.PI_Foo... / XPPython3.I_PI_Foo...; here
    # PythonPlugins is on sys.path, and XPPython3 importable), so relative imports work.
    for root, prefix, package in ((PYTHON_PLUGINS, "PI_", []), (XPPYTHON3, "I_PI_", ["XPPython3"])):
        rel = os.path.relpath(path, root)
        parts = rel.split(os.sep)
        if len(parts) > 1 and parts[0].startswith(prefix) and not rel.startswith(".."):
            return importlib.import_module(".".join(package + parts[:-1] + [os.path.splitext(parts[-1])[0]]))
    name = os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def make_theme(name: Optional[str]) -> Any:
    from XPPython3.xp_imgui.imgee import themes      # pylint: disable=import-outside-toplevel
    idx = 0
    if name:
        matches = [i for i, n in enumerate(themes.THEME_NAMES) if n.lower().startswith(name.lower())]
        if not matches:
            raise SystemExit(f"--theme: no theme starts with {name!r}; themes: {themes.THEME_NAMES}")
        idx = matches[0]
    return themes.SharedTheme(idx)


def construct(cls: type, **available: Any) -> Any:
    try:
        params = inspect.signature(cls).parameters
    except (TypeError, ValueError):
        params = {}
    return cls(**{k: v for k, v in available.items() if k in params})


def start_app(run: Runner, spec: str, theme: Any, size: Optional[tuple[int, int]]) -> tuple[Any, StandaloneWindow]:
    """Open the window for `spec`; return (draw object, its window)."""
    def open_for(obj: Any, title: str, default: tuple[int, int], font_size: Optional[float] = None) -> StandaloneWindow:
        win = run.open_window(obj.draw, title, size or default, theme, font_size=font_size)
        if hasattr(obj, "win"):
            obj.win = win
        return win

    if spec == "imgui-demo":
        from XPPython3.xp_imgui import imgui          # pylint: disable=import-outside-toplevel

        class ImguiDemo:
            def draw(self, _wid: Any, _ref: Any) -> None:
                imgui.text("Dear ImGui's demo window is a window of its own, inside this one:")
                imgui.show_demo_window()
        obj = ImguiDemo()
        return obj, open_for(obj, "Dear ImGui demo (XPPython3 ImGui)", (1280, 860))
    if spec == "dashboard":
        mod = load_plugin_module("PI_ImguiImGeeDashboard.py")
        obj = construct(mod.Dashboard, theme=theme)
        return obj, open_for(obj, "ImGee Visual Gallery Dashboard", (mod.WIDTH, mod.HEIGHT), mod.BASE_SIZE)
    if spec == "showcase":
        mod = load_plugin_module("PI_ImguiImGeeDashboard.py")
        obj = construct(mod.ShowcaseWindow, theme=theme)
        return obj, open_for(obj, "ImGee Showcase -- ShowImGeeDemoContent()", (980, 760), mod.BASE_SIZE)
    if spec == "luigee":
        mod = load_plugin_module("PI_ImguiLuiGeeXPPython3.py")
        guide: dict[str, Any] = {}

        def open_guide() -> None:
            if guide.get("win") in run.windows:
                glfw.glfwFocusWindow(guide["win"].handle)
                return
            g = mod.GuideWindow()
            guide["win"] = run.open_window(g.draw, "LuiGee UX Guide", (980, 760), theme)
        obj = construct(mod.Demo, theme=theme, open_guide=open_guide)
        return obj, open_for(obj, "LuiGee Modern UI Demo (XPPython3 ImGui)", (mod.BASELINE_W, mod.BASELINE_H))
    if spec == "console":
        mod = load_plugin_module("I_PI_Devel/devel/console.py")
        con = mod.Console()                       # no request=: ^R / ^Q / Pop-out need X-Plane
        con.start()
        win = run.open_window(con.draw, "Console", size or (mod.WIDTH, mod.HEIGHT), con.theme,
                              font_path=mod.font_path(), font_size=mod.FONT_SIZE)
        con.win = win
        con.cleanup = con.stop                    # type: ignore[attr-defined]  (main() calls cleanup())
        return con, win
    if spec in ("imgui-canvas", "panel-canvas", "opengl-canvas"):
        base = load_plugin_module("I_PI_Devel/devel/canvas.py")
        module, cls = {"imgui-canvas": ("imgui_canvas", "ImguiCanvas"), "panel-canvas": ("panel_canvas", "PanelCanvas"),
                       "opengl-canvas": ("opengl_canvas", "OpenGLCanvas")}[spec]
        mod = load_plugin_module(f"I_PI_Devel/devel/{module}.py")
        live = getattr(mod, cls)(theme=theme)

        def open_display() -> None:
            if live.display_win in run.windows:
                glfw.glfwFocusWindow(live.display_win.handle)
                return
            size = (base.DISPLAY_W, base.DISPLAY_H)
            if spec == "imgui-canvas":
                live.display_win = run.open_window(live.display_draw, live.title(), size, theme)
            else:
                live.display_win = run.open_panel_window(live.display_draw, live.title(), size,
                                                         panel=spec == "panel-canvas")
            live.display_win.setOnClose(lambda _w: live.display_closed())
        live.open_display = open_display
        win = open_for(live, f"{live.NAME} Editor", (base.EDITOR_W, base.EDITOR_H))
        open_display()
        return live, win
    if spec == "imgee":
        mod = load_plugin_module("PI_ImguiImGee.py")
        cls = next(c for n, c in vars(mod).items() if inspect.isclass(c) and hasattr(c, "draw")
                   and c.__module__ == mod.__name__ and n != "PythonInterface")
        obj = construct(cls, theme=theme)
        return obj, open_for(obj, "ImGee Demo (XPPython3 ImGui)", (1100, 800))
    if ":" in spec:
        path, cls_name = spec.rsplit(":", 1)
        mod = load_plugin_module(path)
        obj = construct(getattr(mod, cls_name), theme=theme)
        return obj, open_for(obj, f"{os.path.basename(path)}:{cls_name}", (1000, 760))
    raise SystemExit(f"unknown app {spec!r}: dashboard, showcase, luigee, imgee, imgui-canvas, panel-canvas, opengl-canvas, console, imgui-demo, or "
                     "FILE.py:Class")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("app")
    ap.add_argument("--gl", action="store_true")
    ap.add_argument("--size")
    ap.add_argument("--theme")
    ap.add_argument("--x1", action="store_true")
    ap.add_argument("--exec", dest="exec_code")
    ap.add_argument("--frames", type=int)
    ap.add_argument("--screenshot")
    ap.add_argument("--hidden", action="store_true")
    ap.add_argument("--font-size", type=float)
    args = ap.parse_args()
    if args.screenshot and not args.frames:
        args.frames = 30
    size = tuple(int(v) for v in args.size.lower().split("x")) if args.size else None

    if not glfw.glfwInit():
        raise SystemExit("glfwInit failed")
    run = Runner(args)
    XP.run = run
    try:
        theme = make_theme(args.theme)
        app, win = start_app(run, args.app, theme, size)      # type: ignore[arg-type]
        app_theme = getattr(app, "theme", None)
        if args.theme and app_theme is not None:            # --theme over the app's own (e.g. remembered) choice
            app_theme.set(make_theme(args.theme).index)
        before_first = None
        if args.exec_code:
            from XPPython3.xp_imgui import imgui          # pylint: disable=import-outside-toplevel

            def before_first() -> None:
                exec(args.exec_code, {"app": app, "host": win, "imgui": imgui, "run": run})  # pylint: disable=exec-used
        run.loop(args.frames, args.screenshot, before_first)
        cleanup = getattr(app, "cleanup", None)
        if callable(cleanup):
            cleanup()
    finally:
        glfw.glfwTerminate()


if __name__ == "__main__":
    main()
