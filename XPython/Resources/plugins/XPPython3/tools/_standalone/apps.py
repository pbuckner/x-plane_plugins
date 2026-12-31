"""The apps: loading a plugin module, picking its draw class, and main()."""
import argparse
import ctypes
import importlib.util
import inspect
import os
import sys
import types
from typing import Any, Optional

from .fake_xp import XP
from .glfw_lib import _pair, glfw, raise_window
from .paths import PYTHON_PLUGINS, XPPYTHON3
from .windows import BUNDLE, Runner, StandaloneWindow

_hidden: list[Any] = []                                  # hide_bundle()'s modules: kept, only not importable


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
    # PythonPlugins is on sys.path, and XPPython3 importable), so relative imports work. XPPython3's own packages
    # too (updater/pip.py is XPPython3.updater.pip: as `pip`, it would hide the real one).
    for root, prefix, package in ((PYTHON_PLUGINS, "PI_", []), (XPPYTHON3, "I_PI_", ["XPPython3"])):
        rel = os.path.relpath(path, root)
        parts = rel.split(os.sep)
        own = root == XPPYTHON3 and os.path.exists(os.path.join(root, parts[0], "__init__.py"))
        if len(parts) > 1 and (parts[0].startswith(prefix) or own) and not rel.startswith(".."):
            return importlib.import_module(".".join(package + parts[:-1] + [os.path.splitext(parts[-1])[0]]))
    name = os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def hide_bundle() -> None:
    """--binding pyimgui: make imgui_bundle and imgee fail to import, as before XPPython3 has downloaded them, so
    a window which needs them is found out here. (GLFW, already loaded from imgui_bundle, stays.)"""
    packages = ("imgui_bundle", "imgee")
    for name in [n for n in sys.modules if n.split(".")[0] in packages]:
        _hidden.append(sys.modules.pop(name))
    for name in packages:
        sys.modules[name] = None                         # type: ignore[assignment]


def make_theme(name: Optional[str]) -> Any:
    from imgee import themes      # pylint: disable=import-outside-toplevel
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


def workarea() -> tuple[int, int, int, int]:
    """The main screen's usable area (x, y, width, height): GLFW's screen coordinates, y down."""
    x, y, w, h = ctypes.c_int(), ctypes.c_int(), ctypes.c_int(), ctypes.c_int()
    glfw.glfwGetMonitorWorkarea(glfw.glfwGetPrimaryMonitor(), ctypes.byref(x), ctypes.byref(y), ctypes.byref(w),
                                ctypes.byref(h))
    return x.value, y.value, (w.value or 1920), (h.value or 1080)


def start_app(run: Runner, spec: str, theme: Any, size: Optional[tuple[int, int]]) -> tuple[Any, StandaloneWindow]:
    """Open the window for `spec`; return (draw object, its window)."""
    def open_for(obj: Any, title: str, default: tuple[int, int], font_size: Optional[float] = None) -> StandaloneWindow:
        win = run.open_window(obj.draw, title, size or default, theme, font_size=font_size)
        if hasattr(obj, "win"):
            obj.win = win
        return win

    if spec == "imgui-demo":
        class ImguiDemo:
            def draw(self, _wid: Any, _ref: Any) -> None:
                imgui = run.windows[0].adapter.imgui
                imgui.text("Dear ImGui's demo window is a window of its own, inside this one:")
                imgui.show_demo_window()
        obj = ImguiDemo()
        return obj, open_for(obj, "Dear ImGui demo (XPPython3 ImGui)", (1280, 860))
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

        devel = load_plugin_module("I_PI_Devel/I_PI_Devel.py")   # (where it places the windows, in X-Plane)
        area = workarea()
        editor: list[StandaloneWindow] = []

        def open_display() -> None:
            if live.display_win in run.windows:
                raise_window(live.display_win.handle)          # to the front; the editor keeps the keyboard
                return
            size = live.display_size_wanted()                   # the code's WIDTH, HEIGHT (else the default)
            if spec == "imgui-canvas":
                live.display_win = run.open_window(live.display_draw, live.title(), size, theme)
            else:
                live.display_win = run.open_panel_window(live.display_draw, live.title(), size,
                                                         panel=spec == "panel-canvas")
            live.display_win.setOnClose(lambda _w: live.display_closed())
            if editor:                                          # as in X-Plane: over the editor's top-right corner
                ex, ey = _pair(glfw.glfwGetWindowPos, editor[0].handle)
                ew = editor[0].size[0]
                x = min(ex + ew + devel.DISPLAY_OFFSET, area[0] + area[2] - 10) - size[0]
                y = max(ey - devel.DISPLAY_OFFSET, area[1] + 10)
                glfw.glfwSetWindowPos(live.display_win.handle, max(area[0] + 10, x), y)
        live.open_display = open_display
        win = open_for(live, f"{live.NAME} Editor", (base.EDITOR_W, base.EDITOR_H))
        glfw.glfwSetWindowPos(win.handle, area[0] + 60, area[1] + devel.EDITOR_TOP_GAP)
        editor.append(win)
        open_display()
        return live, win
    if ":" in spec:
        path, cls_name = spec.rsplit(":", 1)
        mod = load_plugin_module(path)
        obj = construct(getattr(mod, cls_name), theme=theme)
        return obj, open_for(obj, f"{os.path.basename(path)}:{cls_name}", (1000, 760))
    raise SystemExit(f"unknown app {spec!r}: imgui-canvas, panel-canvas, opengl-canvas, console, imgui-demo, or "
                     "FILE.py:Class")


class Devel:
    """What another plugin can ask of I_PI_Devel: xp.getPluginInstance('xppython3.devel').openInImguiCanvas()."""

    def __init__(self, run: Runner) -> None:
        self.run = run
        self.canvas: Any = None
        self.editor: Optional[StandaloneWindow] = None

    def openInImguiCanvas(self, code: str, name: str = "code") -> bool:
        self.run.later.append(lambda: self._open(code, name))
        return True

    def _open(self, code: str, name: str) -> None:
        if self.canvas is None or self.editor is None:
            self.canvas, self.editor = start_app(self.run, "imgui-canvas", make_theme(None), None)
            self.editor.setOnClose(lambda _win: self.close())
        else:
            self.canvas.open_display()
            raise_window(self.editor.handle)
        self.canvas.load(code, name)

    def close(self) -> None:
        """The editor is closed (or the program ends): its display window too, as in X-Plane."""
        if self.canvas is not None:
            live, self.canvas, self.editor = self.canvas, None, None
            if live.display_win in self.run.windows:
                self.run.close_window(live.display_win)
            live.cleanup()


def main(doc: str) -> None:
    """doc: the launcher's docstring (the usage: --help)."""
    ap = argparse.ArgumentParser(description=doc.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=doc)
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
    ap.add_argument("--font")
    ap.add_argument("--binding", choices=("bundle", "pyimgui"), default="bundle")
    args = ap.parse_args()
    if args.font and not os.path.exists(args.font):
        ap.error(f"--font: no file {args.font}")
    bundle = args.binding == BUNDLE
    if not bundle:
        if args.app != "imgui-demo" and ":" not in args.app:
            ap.error(f"{args.app} is written for imgui-bundle: --binding pyimgui is for imgui-demo and FILE.py:Class")
        if args.theme:
            ap.error("--theme needs imgui-bundle (the themes are ImGee's)")
        hide_bundle()
    if args.screenshot and not args.frames:
        args.frames = 30
    size = tuple(int(v) for v in args.size.lower().split("x")) if args.size else None

    if not glfw.glfwInit():
        raise SystemExit("glfwInit failed")
    run = Runner(args)
    XP.run = run
    devel = Devel(run)
    if args.app != "imgui-canvas" and bundle:            # (that one is Canvas itself)
        XP.plugins["xppython3.devel"] = devel
    try:
        theme = make_theme(args.theme) if bundle else None
        app, win = start_app(run, args.app, theme, size)      # type: ignore[arg-type]
        app_theme = getattr(app, "theme", None)
        if args.theme and app_theme is not None:            # --theme over the app's own (e.g. remembered) choice
            app_theme.set(make_theme(args.theme).index)
        if args.exec_code:
            def before_first() -> None:
                exec(args.exec_code, {"app": app, "host": win, "imgui": win.adapter.imgui, "run": run})  # pylint: disable=exec-used
        else:
            before_first = None
        run.loop(args.frames, args.screenshot, before_first)
        devel.close()
        cleanup = getattr(app, "cleanup", None)
        if callable(cleanup):
            cleanup()  # pylint: disable=not-callable
    finally:
        glfw.glfwTerminate()
