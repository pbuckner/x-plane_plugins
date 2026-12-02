# imgee.themes: ImGee's color themes (Charcoal, Rusty, Paper Light) and Dear ImGui's own.
#
#     from XPPython3.xp_imgui.imgee import themes
#     themes.apply_default_theme()                 # Charcoal
#     themes.apply_theme(themes.THEME_NAMES.index("Paper Light"))
#
# One theme for all of a plugin's windows:
#     self.theme = themes.SharedTheme()            # owned by YOUR plugin
#     win = xp_imgui.Window(..., theme=self.theme) # each window follows it
#     self.theme.set(1)                            # every window, on its next frame
from typing import Any

from .. import _imgui, imgui

_t = _imgui.imgee.themes
THEME_NAMES = _t.THEME_NAMES
THEME_TIPS = _t.THEME_TIPS

style_colors_charcoal = _t.style_colors_charcoal
style_colors_rusty = _t.style_colors_rusty
style_colors_paper_light = _t.style_colors_paper_light
apply_default_theme = _t.apply_default_theme
apply_theme = _t.apply_theme


class SharedTheme:
    """A theme choice shared by a group of windows (typically all of one plugin's). Pass it as
    Window(theme=...) and the window applies the current choice before a frame whenever it has
    changed; set() from any of them changes them all. Without theme=, call follow() at the start of
    a draw callback. theme: an index into THEME_NAMES, or a callable that styles the current context."""

    def __init__(self, theme: Any = 0) -> None:
        self._theme = theme
        self._generation = 0
        self._applied: dict = {}          # ImGui context -> generation last applied there

    def set(self, theme: Any) -> None:
        if theme != self._theme:
            self._theme = theme
            self._generation += 1

    def get(self) -> Any:
        return self._theme

    @property
    def index(self) -> int:
        """The THEME_NAMES index, or -1 when the theme is a callable."""
        return self._theme if isinstance(self._theme, int) else -1

    def follow(self) -> None:
        ctx = imgui.get_current_context()
        if self._applied.get(ctx) == self._generation:
            return
        if callable(self._theme):
            self._theme()
        else:
            apply_theme(self._theme)
        self._applied[ctx] = self._generation

    def forget(self, ctx: Any = None) -> None:
        """Drop a window (its ImGui context) from the bookkeeping; the host does this on delete."""
        self._applied.pop(ctx if ctx is not None else imgui.get_current_context(), None)
