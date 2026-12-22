# Which imgui binding a Window / AvionicsDevice uses.
#
# `imgui` (pyimgui) and imgui_bundle can both be loaded in one process, and a plugin's draw callback
# is written against exactly one of them, so the choice is made PER WINDOW and is EXPLICIT:
#
#     xp_imgui.Window(..., binding="bundle")     # from imgui_bundle import imgui (and import imgee)
#     xp_imgui.Window(..., binding="pyimgui")    # imgui (pyimgui)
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
_VALID = (PYIMGUI, BUNDLE)


def resolve_binding(binding: Union[str, ModuleType, None] = None) -> str:
    """Return PYIMGUI or BUNDLE for a `binding=` argument.

    None -> PYIMGUI. A string must be "pyimgui" or "bundle". A module is matched by name:
    `imgui` / `imgui.core` -> pyimgui; `imgui_bundle` or `imgui_bundle.imgui` (whose
    own name is `imgui_bundle._imgui_bundle.imgui`) -> bundle.
    """
    if binding is None:
        return PYIMGUI
    if isinstance(binding, ModuleType):
        name = binding.__name__
        if name == "imgui" or name.startswith("imgui."):
            return PYIMGUI
        if name == "imgui_bundle" or name.startswith(("imgui_bundle.", "_imgui_bundle")):
            return BUNDLE
        raise ValueError(f"binding module {name!r} is not imgui (pyimgui) or imgui_bundle.imgui")
    if binding in _VALID:
        return binding
    if binding == "xppython3":
        raise ValueError('binding="xppython3" has been replaced by binding="bundle" (the same ImGui and imgee)')
    raise ValueError(f"binding must be one of {_VALID}, an imgui module, or None; not {binding!r}")
