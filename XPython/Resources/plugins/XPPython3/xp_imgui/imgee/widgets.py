# xp_imgui.imgee.widgets: ImGee (the XPython/ImGee submodule), bound in XPython/_imgui/imgee and built into _imgui.
#     from XPPython3.xp_imgui.imgee import widgets
import sys
from .. import _imgui

sys.modules[__name__] = _imgui.imgee.widgets
