# Which imgui binding a Window / AvionicsDevice uses.
#
# `imgui` (pyimgui), `imgui_bundle` and XPPython3's own ImGui (xp_imgui.imgui) can
# all be loaded in one process, and a plugin's draw callback is written against
# exactly one of them, so the choice is made PER WINDOW and is EXPLICIT:
#
#     xp_imgui.Window(..., binding="xppython3")  # XPPython3.xp_imgui.imgui
#     xp_imgui.Window(..., binding="bundle")
#     xp_imgui.Window(..., binding=imgui)        # the module you imported
#
# Omitted, it defaults to "pyimgui" so existing plugins keep working unchanged.
# This module imports neither binding nor xp.

from types import ModuleType
from typing import Union

# ImGui marks "no mouse" with -FLT_MAX (the largest 32-bit float, negated).
FLT_MAX = 3.4028234663852886e38

PYIMGUI = "pyimgui"
BUNDLE = "bundle"
XPIMGUI = "xppython3"
_VALID = (PYIMGUI, BUNDLE, XPIMGUI)


def resolve_binding(binding: Union[str, ModuleType, None] = None) -> str:
    """Return PYIMGUI, BUNDLE or XPIMGUI for a `binding=` argument.

    None -> PYIMGUI. A string must be "pyimgui", "bundle" or "xppython3". A module is
    matched by name: `imgui` / `imgui.core` -> pyimgui; `imgui_bundle` or
    `imgui_bundle.imgui` (including its internal _imgui_bundle.imgui name) -> bundle;
    `XPPython3.xp_imgui.imgui` (whose own name is `_imgui.imgui`) -> xppython3.
    """
    if binding is None:
        return PYIMGUI
    if isinstance(binding, ModuleType):
        name = binding.__name__
        if name == "imgui" or name.startswith("imgui."):
            return PYIMGUI
        if name == "imgui_bundle" or name.startswith("imgui_bundle."):
            return BUNDLE
        if name == "_imgui" or name.startswith("_imgui.") or name.startswith("XPPython3.xp_imgui.imgui"):
            return XPIMGUI
        raise ValueError(f"binding module {name!r} is not imgui, imgui_bundle or XPPython3.xp_imgui.imgui")
    if binding in _VALID:
        return binding
    raise ValueError(f"binding must be one of {_VALID}, an imgui module, or None; not {binding!r}")
