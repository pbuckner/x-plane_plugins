# Type stub for xp_imgui.imgee.badges (ImGee's widgets/imgui_badges.h).
from enum import IntEnum
from typing import Optional, Sequence, Union

from .. import imgui

class BadgeVariant(IntEnum):
    default = 0
    primary = 1
    success = 2
    warning = 3
    danger = 4
    info = 5

_Color = Union[imgui.ImVec4, Sequence[float], int]
ROUNDING_PILL: float

def badge(text: str, bg: Union[BadgeVariant, _Color, None] = None, fg: Optional[_Color] = None,
          rounding: float = -1.0, icon: Optional[str] = None) -> None:
    """bg: a BadgeVariant (default) or a colour; icon: a vector icon name or registered memory image."""
def pill(text: str, bg: Union[BadgeVariant, _Color, None] = None, fg: Optional[_Color] = None,
         icon: Optional[str] = None) -> None: ...
def kbd(key_label: str) -> None: ...
def tag(text: str, bg: Union[BadgeVariant, _Color, None] = None, fg: Optional[_Color] = None,
        rounding: float = -1.0, icon: Optional[str] = None) -> None: ...
def key(key_label: str) -> None: ...
def key_cap(key_label: str) -> None: ...
