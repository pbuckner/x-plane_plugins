# Type stub for xp_imgui.imgee.viewer (ImGee's extensions/DocViewer and extensions/Viewport).
from typing import Any, Callable, Optional, Union, final

from .. import imgui

_Point = Union[imgui.ImVec2, tuple[float, float]]

THEME_CHARCOAL: int
THEME_RUSTY: int
THEME_DARK: int
THEME_CLASSIC: int
THEME_LIGHT: int

@final
class ZoomableViewport:
    zoom: float
    default_zoom: float
    last_zoom: float
    min_zoom: float
    max_zoom: float
    wheel_step: float
    button_step: float
    enable_ctrl_wheel: bool
    border: bool
    @property
    def zoom_percent(self) -> int: ...
    def __init__(self, **state: Any) -> None: ...
    def begin(self, str_id: str, size: Optional[_Point] = None, flags: int = ...) -> bool:
        """Always call end()."""
    def end(self) -> None: ...
    def controls(self, id_suffix: str = "##imgee_zoom_ctrl") -> bool: ...
    def set_zoom(self, zoom: float, /) -> bool: ...
    def step_zoom(self, delta: float, /) -> bool: ...
    def reset_zoom(self) -> bool: ...
    def toggle_reset_zoom(self) -> bool: ...

@final
class DocumentViewer:
    """Options (constructor keywords and attributes): title, medium_title, compact_title, base_dir,
    footer_hint, show_title_icon, enable_image_lightbox, show_image_captions, enable_table_tooltips,
    scale_row2_with_zoom, show_header_row1, show_header_row2, show_scroll_reset_button,
    show_search_button, enable_search_shortcut, show_opacity_controls, show_theme_picker, show_footer,
    show_footer_close_button, show_fit_button, show_close_button, show_reload_button,
    max_toc_heading_level, toc_width."""
    title: Optional[str]
    base_dir: Optional[str]
    toc_width: float
    max_toc_heading_level: int
    theme_index: int
    transparent_hud: bool
    window_opacity: float
    dynamic_cursors_enabled: bool
    is_open: bool
    active_toc_index: int
    zoom: float
    on_close: Optional[Callable[[], Any]]
    on_reload: Optional[Callable[[], Any]]
    @property
    def toc(self) -> list[tuple[int, str, str]]: ...
    def __init__(self, **options: Any) -> None: ...
    def __getattr__(self, name: str) -> Any: ...
    def draw(self, str_id: str, markdown: str, size: Optional[_Point] = None) -> bool: ...
    def jump_to_heading(self, toc_index: int, /) -> bool: ...
    def jump_to_anchor(self, slug: str, /) -> bool: ...
    def open_search(self) -> None: ...
