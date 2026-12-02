# Which imgui binding a Window / AvionicsDevice uses.
#
# `imgui` (pyimgui) and XPPython3's own ImGui (xp_imgui.imgui) can both be loaded in one
# process, and a plugin's draw callback is written against exactly one of them, so the
# choice is made PER WINDOW and is EXPLICIT:
#
#     xp_imgui.Window(..., binding="xppython3")  # XPPython3.xp_imgui.imgui
#     xp_imgui.Window(..., binding="pyimgui")    # imgui (pyimgui)
#     xp_imgui.Window(..., binding=imgui)        # the module you imported
#
# Omitted, it defaults to "pyimgui" so existing plugins keep working unchanged.
# (imgui_bundle is not supported: XPPython3's own ImGui has its API.)
# This module imports neither binding nor xp.

from types import ModuleType
from typing import Union

# ImGui marks "no mouse" with -FLT_MAX (the largest 32-bit float, negated).
FLT_MAX = 3.4028234663852886e38

PYIMGUI = "pyimgui"
XPIMGUI = "xppython3"
_VALID = (PYIMGUI, XPIMGUI)

_NO_BUNDLE = ("imgui_bundle is not supported: use XPPython3's own ImGui -- binding=\"xppython3\", "
              "from XPPython3.xp_imgui import imgui -- which has the same API")


def resolve_binding(binding: Union[str, ModuleType, None] = None) -> str:
    """Return PYIMGUI or XPIMGUI for a `binding=` argument.

    None -> PYIMGUI. A string must be "pyimgui" or "xppython3". A module is matched by name:
    `imgui` / `imgui.core` -> pyimgui; `XPPython3.xp_imgui.imgui` (whose own name is
    `_imgui.imgui`, or `XPPython3.xp_imgui._imgui.imgui`) -> xppython3. "bundle", or the
    imgui_bundle module, is refused.
    """
    if binding is None:
        return PYIMGUI
    if isinstance(binding, ModuleType):
        name = binding.__name__
        if name == "imgui" or name.startswith("imgui."):
            return PYIMGUI
        # (its own name: "_imgui.imgui", or, imported within XPPython3, "XPPython3.xp_imgui._imgui.imgui")
        if name == "_imgui" or name.startswith(("_imgui.", "XPPython3.xp_imgui.")):
            return XPIMGUI
        if name == "imgui_bundle" or name.startswith(("imgui_bundle.", "_imgui_bundle")):
            raise ValueError(_NO_BUNDLE)
        raise ValueError(f"binding module {name!r} is not imgui (pyimgui) or XPPython3.xp_imgui.imgui")
    if binding in _VALID:
        return binding
    if binding == "bundle":
        raise ValueError(_NO_BUNDLE)
    raise ValueError(f"binding must be one of {_VALID}, an imgui module, or None; not {binding!r}")
