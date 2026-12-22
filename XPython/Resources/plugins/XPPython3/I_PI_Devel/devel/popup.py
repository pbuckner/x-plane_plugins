"""The code-assist pop-ups of Canvas's editor and the Console -- the completion list, signature hints and
the Console's history search -- as tooltips made to stand out from the code under them:

    if popup.begin_tooltip():       # in place of imgui.begin_tooltip()
        ...
        imgui.end_tooltip()

  - opaque (a theme's popup background may be partly transparent);
  - a background set off from the window's and the fields': lighter on a dark theme, tinted toward the
    theme's accent on a light one (a theme's own popup background is often within a few percent of them);
  - a 2-px border in the theme's accent color (header_active, as the completion list's selection bar),
    darkened (light themes) or lightened (dark themes) where it is too close to the background to see.
"""
from typing import Any

from imgui_bundle import imgui

from . import highlight as hl

V4 = imgui.ImVec4
BORDER = 2.0        # border width (pixels)
LIFT = 0.12         # dark themes: this far from the lighter of window / field backgrounds toward white
TINT = 0.10         # light themes: this far from white toward the accent color
CONTRAST = 0.35     # least difference in luma between the border and the background


def _mix(a: Any, b: Any, t: float) -> Any:
    """a -> b by t, opaque."""
    return V4(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t, 1.0)


def _luma(c: Any) -> float:
    return 0.299 * c.x + 0.587 * c.y + 0.114 * c.z


def colors() -> tuple[Any, Any]:
    """(background, border) for this frame's theme, both opaque."""
    style = imgui.get_style()
    window, field = style.color_(imgui.Col_.window_bg), style.color_(imgui.Col_.frame_bg)
    accent = style.color_(imgui.Col_.header_active)
    white, black = V4(1.0, 1.0, 1.0, 1.0), V4(0.0, 0.0, 0.0, 1.0)
    light = hl.is_light(window)
    if light:
        background = _mix(white, accent, TINT)
    else:
        field = _mix(window, field, field.w)                  # (a field background may be translucent)
        background = _mix(max(window, field, key=_luma), white, LIFT)
    border = V4(accent.x, accent.y, accent.z, 1.0)
    toward = black if light else white
    for _ in range(10):                  # toward black / white until it stands out from the background
        if abs(_luma(border) - _luma(background)) >= CONTRAST:
            break
        border = _mix(border, toward, 0.2)
    return background, border


def begin_tooltip() -> bool:
    """imgui.begin_tooltip(), styled as above. (The background and border are drawn by begin_tooltip
    itself, so the style is restored straight after it: what the pop-up draws keeps the theme's.)"""
    background, border = colors()
    imgui.push_style_color(imgui.Col_.popup_bg, background)
    imgui.push_style_color(imgui.Col_.border, border)
    imgui.push_style_var(imgui.StyleVar_.popup_border_size, BORDER)
    try:
        return imgui.begin_tooltip()
    finally:
        imgui.pop_style_var()
        imgui.pop_style_color(2)
