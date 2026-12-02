# Type stub for xp_imgui.imgee.demo (ImGee's imgee_demo.h).
from typing import Optional, overload

DEMO_THEME_CHARCOAL: int
DEMO_THEME_RUSTY: int
DEMO_THEME_IMGUI_DARK: int
DEMO_THEME_IMGUI_CLASSIC: int
DEMO_THEME_PAPER_LIGHT: int

def set_tab(tab: int, /) -> None:
    """Select showcase tab 0..7 on the next show_demo_content / show_demo_window call (once; the user can still
    click tabs). ImGee holds it in one global: it goes to whichever showcase draws next, in any window."""
def set_theme(theme: int, /) -> None:
    """Apply showcase theme 0..4 (the DEMO_THEME_* constants) on the next show_demo_content / show_demo_window call
    (once); the showcase's theme picker and embedded DocumentViewer follow. It sets that window's ImGui style."""
def show_demo_content(str_id: str = "##ImGeeDemo", tab: int = -1, host_supports_transparency: bool = True) -> None:
    """tab 0..7 selects that showcase tab for this call; -1 leaves the user's choice.
    host_supports_transparency=False (e.g., a popped-out window) draws it on an opaque backdrop, not "glass"."""
@overload
def show_demo_window(p_open: None = None) -> None: ...
@overload
def show_demo_window(p_open: bool) -> bool: ...
