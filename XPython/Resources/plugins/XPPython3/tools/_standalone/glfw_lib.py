"""GLFW, through ctypes on the libglfw that the `glfw` package (pyGLFW) ships."""
import ctypes
import os
import sys
from typing import Any, Callable

def _load_glfw() -> ctypes.CDLL:
    """Our own handle on pyGLFW's libglfw (its own bindings are not used: ours are below)."""
    try:
        import glfw.library                              # pylint: disable=import-outside-toplevel
    except ImportError as e:
        raise SystemExit("standalone.py needs the glfw package (its libglfw): "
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
        ("glfwSetWindowAttrib", None, [_W, _I, _I]),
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

GLFW_FOCUSED, GLFW_VISIBLE, GLFW_FLOATING, GLFW_HOVERED = 0x20001, 0x20004, 0x20007, 0x2000B
GLFW_COCOA_RETINA_FRAMEBUFFER = 0x23001
GLFW_PRESS, GLFW_RELEASE, GLFW_REPEAT = 1, 0, 2
GLFW_MOD_SHIFT, GLFW_MOD_CONTROL, GLFW_MOD_ALT, GLFW_MOD_SUPER = 1, 2, 4, 8
ScrollFn = ctypes.CFUNCTYPE(None, _W, _D, _D)
CharFn = ctypes.CFUNCTYPE(None, _W, ctypes.c_uint)
KeyFn = ctypes.CFUNCTYPE(None, _W, _I, _I, _I, _I)
EnterFn = ctypes.CFUNCTYPE(None, _W, _I)


def raise_window(win: int) -> None:
    """Bring a window to the front without the keyboard (the focused window keeps it), as
    xp.bringWindowToFront does. GLFW has no such call: on macOS, the NSWindow's orderFront:; elsewhere,
    made floating (above the others) and normal again."""
    cocoa = getattr(glfw, "glfwGetCocoaWindow", None)
    if cocoa is not None and sys.platform == "darwin":
        cocoa.restype, cocoa.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
        objc = ctypes.cdll.LoadLibrary("/usr/lib/libobjc.A.dylib")
        objc.sel_registerName.restype, objc.sel_registerName.argtypes = ctypes.c_void_p, [ctypes.c_char_p]
        send = objc.objc_msgSend
        send.restype, send.argtypes = None, [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        send(cocoa(win), objc.sel_registerName(b"orderFront:"), None)
        return
    glfw.glfwSetWindowAttrib(win, GLFW_FLOATING, 1)
    glfw.glfwSetWindowAttrib(win, GLFW_FLOATING, 0)


def _pair(fn: Callable, win: int, kind: Any = _I) -> tuple:
    a, b = kind(), kind()
    fn(win, ctypes.byref(a), ctypes.byref(b))
    return a.value, b.value
