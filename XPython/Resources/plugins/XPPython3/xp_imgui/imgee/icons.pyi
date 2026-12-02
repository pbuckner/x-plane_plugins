# Type stub for xp_imgui.imgee.icons (ImGee's widgets/imgui_icons.h).
from typing import Optional, Sequence, Union

from .. import imgui

_Color = Union[imgui.ImVec4, Sequence[float], int]
_Point = Union[imgui.ImVec2, tuple[float, float]]

def icon(name: str, size: float = 0.0, color: Optional[_Color] = None) -> None: ...
def icon_button(str_id: str, icon_name: str, size: Optional[_Point] = None, tooltip: Optional[str] = None,
                icon_color: Optional[_Color] = None) -> bool: ...
def button_icon(label: str, icon_name: str, size: Optional[_Point] = None, icon_on_right: bool = False,
                tooltip: Optional[str] = None, icon_color: Optional[_Color] = None) -> bool: ...
def draw_vector_icon(draw_list: Optional[imgui.ImDrawList], pos: _Point, size: float, col: int, name: str, /) -> bool:
    """draw_list: this frame's window, foreground or background draw list, or None (the window's)."""
def normalize_icon_name(name: str, /) -> str: ...
def is_vector_icon(name: str, /) -> bool: ...
