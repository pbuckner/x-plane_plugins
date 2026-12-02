"""Python syntax highlighting for ImGui text, shared by Canvas and Console.

highlight(source, names) splits source into per-line (start, end, kind) spans; draw_line() draws a line with
them through a draw list. To highlight an InputText, draw it with transparent text (its selection and cursor
still show) and draw the text again over it, at the positions ImGui uses -- see overlay_input() and
overlay_multiline(). Text widths are the sum of the glyphs' advances (text_width()), as ImGui lays text out:
not imgui.calc_text_size(), which rounds up to a whole pixel -- per token, that drifts right of ImGui's cursor.
"""
import builtins
import keyword
import re
from typing import Any, Iterable, Optional

from XPPython3.xp_imgui import imgui

V2 = imgui.ImVec2
V4 = imgui.ImVec4
Spans = list[tuple[int, int, str]]

KEYWORDS = set(keyword.kwlist) | {"match", "case"}
CONSTANTS = {"True", "False", "None", "self"}
BUILTINS = {n for n in dir(builtins) if not n.startswith("_")} - CONSTANTS

TOKEN_RE = re.compile(r"""
    (?P<comment>\#.*)
  | (?P<tstring>[rRbBuUfF]{0,2}(?:'{3}|"{3}))
  | (?P<string>[rRbBuUfF]{0,2}(?:'(?:\\.|[^'\\])*'?|"(?:\\.|[^"\\])*"?))
  | (?P<number>(?<![\w.])(?:0[xXoObB][\da-fA-F_]+|\d[\d_]*\.?[\d_]*(?:[eE][+-]?\d+)?j?|\.\d[\d_]*(?:[eE][+-]?\d+)?j?))
  | (?P<decorator>^\s*@[\w.]+)
  | (?P<name>[A-Za-z_]\w*)
""", re.VERBOSE)

PALETTES = {   # kind -> (dark theme color, light theme color)
    "keyword": ((0.80, 0.52, 0.92), (0.55, 0.15, 0.65)),
    "constant": ((0.92, 0.60, 0.38), (0.70, 0.30, 0.05)),
    "builtin": ((0.45, 0.78, 0.95), (0.05, 0.40, 0.65)),
    "injected": ((0.40, 0.85, 0.75), (0.00, 0.50, 0.45)),
    "hook": ((1.00, 0.85, 0.45), (0.65, 0.45, 0.00)),
    "defname": ((0.45, 0.68, 1.00), (0.10, 0.30, 0.80)),
    "string": ((0.62, 0.82, 0.45), (0.20, 0.50, 0.10)),
    "number": ((0.90, 0.68, 0.42), (0.65, 0.35, 0.10)),
    "comment": ((0.52, 0.56, 0.58), (0.45, 0.48, 0.50)),
    "decorator": ((0.95, 0.80, 0.40), (0.60, 0.45, 0.00)),
}


def highlight(source: str, names: Optional[dict[str, str]] = None) -> list[Spans]:
    """Per line: (start, end, kind) spans; the gaps are plain text. names: extra name -> kind (e.g. the
    names a namespace provides -> "injected"); keywords, constants and def/class names come first."""
    names = names or {}
    out: list[Spans] = []
    open_delim: Optional[str] = None                 # inside a triple-quoted string from an earlier line
    for line in source.split("\n"):
        spans: Spans = []
        pos = 0
        if open_delim:
            end = line.find(open_delim)
            if end < 0:
                out.append([(0, len(line), "string")])
                continue
            spans.append((0, end + 3, "string"))
            pos, open_delim = end + 3, None
        after_def = False
        while pos < len(line):
            m = TOKEN_RE.search(line, pos)
            if not m:
                break
            kind, a, b = m.lastgroup or "", m.start(), m.end()
            if kind == "tstring":
                delim = line[b - 3:b]
                end = line.find(delim, b)
                if end < 0:
                    spans.append((a, len(line), "string"))
                    open_delim = delim
                    break
                b = end + 3
                kind = "string"
            elif kind == "name":
                word = line[a:b]
                attribute = line[:a].rstrip().endswith(".")
                if after_def:
                    kind = "defname"
                elif word in KEYWORDS:
                    kind = "keyword"
                elif word in CONSTANTS:
                    kind = "constant"
                elif word in names and not attribute:
                    kind = names[word]
                elif word in BUILTINS and not attribute:
                    kind = "builtin"
                else:
                    kind = ""
                after_def = word in ("def", "class")
            elif kind == "decorator":
                a = b - len(line[a:b].lstrip())
            if kind:
                spans.append((a, b, kind))
            pos = max(b, pos + 1)
        out.append(spans)
    return out


def is_light(color: Any) -> bool:
    return (0.299 * color.x + 0.587 * color.y + 0.114 * color.z) > 0.5


def palette(light: bool, alpha: float = 1.0) -> dict[str, int]:
    """kind -> color (u32) for a light or dark background."""
    return {k: imgui.get_color_u32(V4(*(c[1] if light else c[0]), alpha)) for k, c in PALETTES.items()}


_adv_key: Any = None                 # (font, size) the advances are for
_adv: dict[str, float] = {}


def text_width(s: str) -> float:
    """Width of s in the current font, as ImGui lays it out: the sum of the glyphs' advances."""
    global _adv_key, _adv  # pylint: disable=global-statement
    key = (id(imgui.get_font()), imgui.get_font_size())
    if key != _adv_key:
        _adv_key, _adv = key, {}
    adv = _adv
    w = 0.0
    baked = None
    for c in s:
        a = adv.get(c)
        if a is None:
            if baked is None:
                baked = imgui.get_font_baked()
            a = adv[c] = baked.get_char_advance(ord(c))
        w += a
    return w


def column_at(s: str, x: float) -> int:
    """The character boundary in s nearest to x (from the start of s)."""
    w = 0.0
    for i, c in enumerate(s):
        a = text_width(c)
        if x < w + a / 2:
            return i
        w += a
    return len(s)


def draw_line(dl: Any, x: float, y: float, line: str, spans: Iterable[tuple[int, int, str]],
              colors: dict[str, int], plain: int, right: float) -> None:
    """line at (x, y) in the current font, its spans in their colors, the rest in plain; stops past right."""
    font, fs = imgui.get_font(), imgui.get_font_size()
    pos = 0
    for a, b, kind in spans:
        if a > pos:
            dl.add_text(font, fs, V2(x, y), plain, line[pos:a])
            x += text_width(line[pos:a])
        if x > right:
            return
        dl.add_text(font, fs, V2(x, y), colors.get(kind, plain), line[a:b])
        x += text_width(line[a:b])
        pos = b
    if pos < len(line) and x <= right:
        dl.add_text(font, fs, V2(x, y), plain, line[pos:])


def overlay_input(wid: int, text: str, spans: Spans, colors: dict[str, int]) -> None:
    """Over the single-line InputText just drawn (id wid, drawn with transparent text): text, highlighted."""
    style = imgui.get_style()
    rmin, rmax = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    state = imgui.internal.get_input_text_state(wid) if imgui.is_item_active() else None
    scroll_x = state.scroll.x if state is not None else 0.0
    x0 = rmin.x + style.frame_padding.x - scroll_x
    y0 = rmin.y + style.frame_padding.y
    dl = imgui.get_window_draw_list()
    dl.push_clip_rect(V2(rmin.x + style.frame_padding.x, rmin.y), V2(rmax.x - style.frame_padding.x, rmax.y), True)
    draw_line(dl, x0, y0, text, spans, colors, imgui.get_color_u32(imgui.Col_.text), rmax.x)
    dl.pop_clip_rect()


def multiline_child(label: str, wid: int) -> Any:
    """The child window of input_text_multiline(label) (id wid), just drawn in the current window."""
    parent = imgui.internal.get_current_window()
    return imgui.internal.find_window_by_name(f"{parent.name}/{label}_{wid & 0xFFFFFFFF:08X}")


def multiline_origin(child: Any, wid: int, active: bool) -> tuple[float, float]:
    """Screen position of the first character of a multi-line InputText (scrolling included)."""
    style = imgui.get_style()
    state = imgui.internal.get_input_text_state(wid) if active else None
    scroll_x = state.scroll.x if state is not None else 0.0
    return (child.pos.x + style.frame_padding.x - scroll_x,
            child.pos.y + style.frame_padding.y - child.scroll.y)


def overlay_multiline(label: str, wid: int, text: str, lines_spans: list[Spans], colors: dict[str, int],
                      active: bool) -> Optional[tuple[Any, float, float]]:
    """Over the input_text_multiline(label) just drawn (id wid, transparent text): text, highlighted, one line
    per font size. -> (its child window, x0, y0) for further drawing, or None."""
    child = multiline_child(label, wid)
    if child is None:
        return None
    x0, y0 = multiline_origin(child, wid, active)
    fs = imgui.get_font_size()
    clip = child.inner_clip_rect
    lines = text.split("\n")
    first = max(0, int((clip.min.y - y0) // fs))
    last = min(len(lines), int((clip.max.y - y0) // fs) + 1)
    dl = child.draw_list
    dl.push_clip_rect(clip.min, clip.max, False)
    plain = imgui.get_color_u32(imgui.Col_.text)
    for n in range(first, last):
        if lines[n]:
            draw_line(dl, x0, y0 + n * fs, lines[n], lines_spans[n] if n < len(lines_spans) else (),
                      colors, plain, clip.max.x)
    dl.pop_clip_rect()
    return child, x0, y0
