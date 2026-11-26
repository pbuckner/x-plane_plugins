# Dear ImGui internals (imgui_internal.h) for XPPython3's own ImGui:
#
#     from XPPython3.xp_imgui import imgui
#     imgui.internal.get_current_window()          # the usual way
#
#     from XPPython3.xp_imgui import imgui_internal  # the same module, by name
#
# This is the module imgui.internal refers to. It exists under this name so it can have its own type
# stub (imgui_internal.pyi): xp_imgui.imgui is a module, not a package, so a stub cannot give it
# a submodule.
import sys

from . import imgui as _imgui

sys.modules[__name__] = _imgui.internal
