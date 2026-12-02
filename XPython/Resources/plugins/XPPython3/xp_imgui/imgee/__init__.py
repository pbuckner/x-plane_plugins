# ImGee (https://github.com/slgoldberg/ImGee) for xp_imgui windows drawn with XPPython3's own ImGui
# (binding="xppython3"). ImGee's C++ (the XPython/ImGee submodule, unmodified) is compiled into
# xp_imgui/_imgui with the ImGui it draws with; a thin Python C-API layer (XPython/_imgui/imgee)
# exposes it. Import the submodule you need:
#
#     from XPPython3.xp_imgui import imgui
#     from XPPython3.xp_imgui.imgee import widgets, markdown, tooltip, themes
#
# Submodules: themes, badges, icons, widgets, tooltip, markdown, typography, viewer, demo
# (demo.show_demo_content() shows every feature).
#
# ImGee keeps some state per ImGui context (per window). It is dropped automatically when the
# window is deleted (an ImGui shutdown hook on the context), so plugins have nothing to clean up.
from .. import _imgui

IMGEE_VERSION: str = _imgui.imgee.IMGEE_VERSION
IMGEE_VERSION_NUM: int = _imgui.imgee.IMGEE_VERSION_NUM
live_contexts = _imgui.imgee.live_contexts
# ImGee widgets' hover cursors (hand, resize, ...): one switch for every window, not per window.
set_dynamic_cursors_enabled = _imgui.imgee.set_dynamic_cursors_enabled
get_dynamic_cursors_enabled = _imgui.imgee.get_dynamic_cursors_enabled
