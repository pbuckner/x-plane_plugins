#!/usr/bin/env python3
"""standalone -- run xp_imgui windows (XPPython3's ImGui + ImGee, or any plugin's draw class) in a
desktop window, without X-Plane.

    tools/standalone.py imgui-canvas         I_PI_Devel's ImGui Canvas (live drawing) editor and display windows
    tools/standalone.py panel-canvas         I_PI_Devel's Panel Canvas: the same, drawing with panel graphics
                                             (the common calls emulated with OpenGL: see _standalone/fake_xp.py)
    tools/standalone.py opengl-canvas        I_PI_Devel's OpenGL Canvas: the same, drawing with OpenGL (GL, xpgl)
    tools/standalone.py console              I_PI_Devel's Console (Python interpreter) window
    tools/standalone.py imgui-demo           Dear ImGui's own demo window
    tools/standalone.py PI_Foo.py:ClassName  any class with a draw(windowID, refCon) method; it is
                                             constructed with theme= when it takes it.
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
                         and `run` in scope, e.g. --exec "app.search = 'knob'"
    --frames N           stop after N frames
    --screenshot FILE    with --frames: save the last frame as a PNG (at the framebuffer's resolution), then exit
    --hidden             do not show the window (for --screenshot runs)
    --font-size PX       default font size (default 16, or the app's own)
    --font FILE          default font, a .ttf or .otf (default: ImGee's Roboto; pyimgui: ImGui's built-in font,
                         which ignores --font-size)
    --binding NAME       bundle (the default) or pyimgui: the ImGui the app draws with, as xp_imgui.Window's
                         binding=. With pyimgui, for imgui-demo and FILE.py:Class only, importing imgui_bundle or
                         imgee fails, as before XPPython3 has downloaded them; no ImGee themes

It runs under XPPython3's own Python (Resources/plugins/XPPython3/mac_x64/python3.12/...), so it sees the
modules installed with XPPython3 (PyOpenGL, Pillow ...); started with another Python it re-executes itself
under that one. The window comes from GLFW, through the libglfw that imgui-bundle ships (the same one its
own code uses, so only one GLFW is loaded).

X-Plane itself is replaced by a small fake `xp` module: the window's geometry, textures, graphics state,
panel-graphics transforms and drawCalls are real (OpenGL); everything else (commands, menus, datarefs,
flight loops ...) is a stub that does nothing and returns None. Plugins' PythonInterface classes are not
used: only their draw objects.

The code is in the _standalone package beside this launcher (see its __init__): this file only picks the
Python, sets up the import paths, and calls _standalone.apps.main().
"""

import faulthandler
import os
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))       # .../XPPython3/tools
XPPYTHON3 = os.path.dirname(TOOLS)                       # .../XPPython3
PLUGINS = os.path.dirname(XPPYTHON3)                     # .../Resources/plugins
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


if __name__ == "__main__":
    _reexec_under_bundled_python()
    faulthandler.enable()                                # a native crash (segfault) prints the Python stack
    for _p in (TOOLS, PYTHON_PLUGINS, XPPYTHON3, PLUGINS):
        if _p not in sys.path:
            sys.path.insert(0, _p)
    # (after the paths: _standalone, and the XPPython3 it imports, are found through them)
    from _standalone.apps import main                    # pylint: disable=import-outside-toplevel
    main(__doc__ or "")
