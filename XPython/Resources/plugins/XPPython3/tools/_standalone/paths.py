"""Where things are, from this package's place: Resources/plugins/XPPython3/tools/_standalone."""
import importlib.util
import os

PACKAGE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(PACKAGE)                         # .../XPPython3/tools
XPPYTHON3 = os.path.dirname(TOOLS)                       # .../XPPython3
XP_IMGUI = os.path.join(XPPYTHON3, "xp_imgui")
_IMGEE = importlib.util.find_spec("imgee")               # ImGee's Roboto: the imgee package's, else the built-in copy
FONT_DIR = os.path.join(os.path.dirname(_IMGEE.origin) if _IMGEE and _IMGEE.origin else os.path.join(XP_IMGUI, "imgee"),
                        "fonts")
PLUGINS = os.path.dirname(XPPYTHON3)                     # .../Resources/plugins
XPLANE = os.path.dirname(os.path.dirname(PLUGINS))       # the X-Plane folder (fonts, FlyWithLua docs)
PYTHON_PLUGINS = os.path.join(PLUGINS, "PythonPlugins")
