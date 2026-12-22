# pylint: disable=unused-import
# flake8: noqa

# Resources/plugins/XPPython3 is on sys.path (for `import xp`), so this package can also be imported as a
# top-level `xp_imgui`: a second copy of it, with window classes of its own. Refuse that name.
if __name__ == "xp_imgui":
    raise ImportError("import xp_imgui as XPPython3.xp_imgui (`from XPPython3 import xp_imgui`): "
                      "`xp_imgui` alone would be a second copy")

from .window import Window
from .avionics import AvionicsDevice
