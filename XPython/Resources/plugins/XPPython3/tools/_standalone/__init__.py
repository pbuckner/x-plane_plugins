"""The standalone tool's package -- run it with tools/standalone.py (see its docstring):

    glfw_lib.py   GLFW, through ctypes on the libglfw of the `glfw` package
    fake_xp.py    the fake xp module (X-Plane's part), installed as XPPython3.xp when imported
    windows.py    the host windows (GLFW) and the Runner (the frame loop)
    apps.py       loading the apps (plugins' draw classes) and main()
"""
import OpenGL

OpenGL.ERROR_CHECKING = False            # (before anything imports OpenGL.GL)
