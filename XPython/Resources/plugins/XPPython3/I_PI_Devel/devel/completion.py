"""Tab completion's list of candidates, as Canvas's editor and the Console show it.

    cl = CompletionList()
    cl.open(matches, line)          # several matches for the token at the cursor, on line `line`
    cl.update(token, line, active)  # each frame: keep what still matches what is typed (or close)
    if cl: cl.move(+1) / cl.choice() / cl.draw(x, y, token, above)

The owner reads the keys: Up / Down (or Ctrl+P / Ctrl+N) move the selection, Enter or Tab accept
choice(), Esc or Ctrl+G close it. Note that an active InputText takes Enter (and, multi-line, Up / Down)
back every frame -- imgui.internal.set_key_owner(..., lock_this_frame) before it doesn't hold for those.
"""
from typing import List

from imgui_bundle import imgui

from . import highlight as hl, popup

V2 = imgui.ImVec2
SHOWN = 10                  # candidates shown at once (the list scrolls with the selection)
MIN_WIDTH = 120             # the selection bar's minimum width


class CompletionList:
    def __init__(self) -> None:
        self.matches: List[str] = []    # completion candidates (full dotted names) while the list is open
        self.view: List[str] = []       # ... those still matching what is typed
        self.sel = 0
        self.line = 0                   # the line it was opened on: moving off it closes the list

    def __bool__(self) -> bool:
        return bool(self.view)

    def open(self, matches: List[str], line: int = 0) -> None:
        if len(matches) > 1:
            self.matches = self.view = list(matches)
            self.sel, self.line = 0, line

    def close(self) -> None:
        self.matches = self.view = []

    def move(self, step: int) -> None:
        if self.view:
            self.sel = (self.sel + step) % len(self.view)

    def choice(self) -> str:
        return self.view[self.sel % len(self.view)] if self.view else ''

    def update(self, token: str, line: int = 0, active: bool = True) -> None:
        """Keep the list to what still matches token; close it when nothing does, the field is
        inactive, or the cursor has left the line."""
        if not self.matches:
            return
        view = [m for m in self.matches if token and m.startswith(token)]
        if not active or not view or line != self.line:
            self.close()
        elif view != self.view:
            self.view, self.sel = view, 0

    def draw(self, x: float, y: float, token: str, above: bool = False) -> None:
        """The list, as a tooltip, its names lined up under the token's last part: x is the screen x where
        the token starts; y the bottom of its line (above: the top, the list then above it)."""
        if not self.view:
            return
        prefix = token.rsplit(".", 1)[0] + "." if "." in token else ""
        x += hl.text_width(prefix) - imgui.get_style().window_padding.x
        imgui.set_next_window_pos(V2(x, y - 2 if above else y + 2), imgui.Cond_.always, V2(0, 1 if above else 0))
        if not popup.begin_tooltip():
            return
        n = len(self.view)
        first = min(max(0, self.sel - SHOWN // 2), max(0, n - SHOWN))
        dl = imgui.get_window_draw_list()
        for k in range(first, min(n, first + SHOWN)):
            name = self.view[k][len(prefix):]
            if k == self.sel:
                p = imgui.get_cursor_screen_pos()
                w = max(imgui.calc_text_size(name).x, MIN_WIDTH)
                dl.add_rect_filled(V2(p.x - 3, p.y), V2(p.x + w + 3, p.y + imgui.get_text_line_height()),
                                   imgui.get_color_u32(imgui.Col_.header_active))
            imgui.text_unformatted(name)
        if n > SHOWN:
            imgui.text_disabled(f"{self.sel + 1} of {n}")
        imgui.end_tooltip()
