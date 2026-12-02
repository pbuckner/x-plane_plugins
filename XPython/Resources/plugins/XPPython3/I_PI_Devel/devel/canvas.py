"""Canvas -- live coding: edit the code, see a window change (part of I_PI_Devel).

The base of the canvases: ImGui Canvas (devel/imgui_canvas.py: the code draws with ImGui) and Panel Canvas
(devel/panel_canvas.py: with X-Plane's panel graphics). Each has two windows:

  * the editor: a status line, a multi-line Python editor (Python highlighting, line numbers, editing keys --
    see KEY_HELP -- and Python indenting), an output pane and, at the bottom, a toolbar (its Keys button shows
    the keys; Output shows / hides the output pane)
  * the display: a window whose draw function is the draw() you type in the editor

Press Ctrl+Enter in the editor (or the Apply button), or turn on Auto-apply, and the display window
runs the new code on its next frame. Ctrl+Enter and Apply also reopen the display window if it was closed.
The code is a small module, which may define:

    TITLE = "..."         the display window's title (optional)
    def enable(): ...     register / create what the code needs -- as a plugin's XPluginEnable (optional):
                          run after each successful apply (and Reset state) -- e.g. find datarefs, create a flight
                          loop (in a plugin, some of it, e.g. creating commands, would be in XPluginStart)
    def draw(windowID, refCon): ...
                          the display window's draw function: required, with these two parameters (as any
                          X-Plane / xp_imgui.Window draw callback's: the window's ID, and refCon, None here --
                          even if unused); called every frame
    def disable(): ...    unregister / destroy what enable() did -- as a plugin's XPluginDisable (optional): run
                          before the next apply replaces this code (once it compiles and runs), before Reset state,
                          and when the canvas closes. What lives outside `state` and the code -- flight loops,
                          command handlers, datarefs, fonts, textures ... -- needs it: else each apply adds another.

or the same written as methods of a plugin's class -- method-style:

    def enable(self): ...
    def draw(self, windowID, refCon): ...
    def disable(self): ...

where `self` is `state` (below): self.x is state.x. A draw() with exactly three positional parameters is
method-style; enable() / disable() are when they take one parameter. Each hook is either; state is a global too.
(setup() / teardown(), their names before, are refused, with a note.)

plus any helper functions and constants it likes. Every canvas gives it math, time, random, and:

    state                 an object kept across applies (state.default(x=0) sets x only if it is not set yet);
                          "Reset state" empties it
    print(...), log(...)  write to the editor's output pane

and each adds its own (see ImguiCanvas.namespace(), PanelCanvas.namespace()).

Errors never stop the display window: a syntax error, or an exception while the module runs, keeps the last
good code running. An exception in draw() pauses it until the next apply (or Retry); what draw() leaves
unbalanced (a push without its pop ...) is recovered after every draw().

The editor's text is saved to autosave.py on each apply and when the plugin closes, and reloaded the next
time; File... > Open... / Save... read and write other files there. The theme chosen in the toolbar, whether
the output pane is shown, whether the key table is pinned open, Hints, and the font size are remembered in
prefs.json there. "There" is each canvas's own folder in Output/preferences (Canvas.sketch_dir()).
"""
import collections
import inspect
import json
import linecache
import math
import os
import random
import time
import traceback
import types
import webbrowser
from typing import Any, Callable, Optional

from XPPython3 import xp
from XPPython3.xp_imgui import imgee, imgui
from XPPython3.xp_imgui.imgee import markdown, tooltip, typography, widgets
from XPPython3.xp_imgui.imgee.themes import THEME_NAMES, THEME_TIPS, SharedTheme
from . import code_assist

from . import clipboard, highlight as hl, tips

V2 = imgui.ImVec2
V4 = imgui.ImVec4
IT = imgui.InputTextFlags_

FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(imgee.__file__)), "fonts")   # (ImGee's Roboto set)
ROBOTO = os.path.join(FONT_DIR, "Roboto-Regular.ttf")
MONO = os.path.join(FONT_DIR, "RobotoMono-Regular.ttf")
MONO_SIZE = 15
FONT_SCALES = (0.6, 2.5)        # font zoom limits (^= ^- ^0, as in Console), 10% steps

HELP_URL = 'https://xppython3.rtfd.io/en/latest/development/index.html'

# xp.WindowContentTypePanelGraphics or xp.WindowContentTypeOpenGL
CONTENT_TYPE = xp.WindowContentTypePanelGraphics
EDITOR_W, EDITOR_H = 960, 700
DISPLAY_W, DISPLAY_H = 480, 420
AUTO_APPLY_DELAY = 0.6          # seconds after the last keystroke
OUTPUT_LINES = 500

RED = V4(1.0, 0.42, 0.38, 1.0)
GREEN = V4(0.45, 0.85, 0.45, 1.0)
AMBER = V4(1.0, 0.78, 0.30, 1.0)


# ---------------------------------------------------------------------------------------
# The code editor: ImGui's multi-line InputText, with editing keys (KEY_HELP) and Python highlighting
# ---------------------------------------------------------------------------------------
# The highlighting (devel/highlight.py, shared with Console) is an overlay: ImGui draws the text transparent
# (its selection and cursor still show), and the same text is drawn again over it, a token at a time, at the
# positions ImGui uses -- the InputText's child window position + FramePadding - scroll, one line per font
# size. Monospace font.
# The editing keys are applied in the InputText's callback (CallbackAlways), which can move the cursor and
# edit the text; ImGui's own Ctrl+A (select all) and Ctrl+Y (redo) give way to ^A and ^Y.

# The Hints checkbox's tooltip: a canvas adds its own paragraph (HINTS_NAMES) about the names its code knows.
HINTS_HELP = (   # Markdown keeps line breaks: one line per paragraph (the tooltip wraps them)
    "**Signature hints** (this checkbox): while you type a call, its parameters show above the cursor, the one "
    "you are typing highlighted, with the start of its docstring. <kbd>Ctrl+G</kbd> hides the hint until the "
    "next call.\n\n"
    "**Completion** (always): <kbd>Tab</kbd> after a name completes it -- names, `module.` and `object.` "
    "attributes, keywords, builtins. When several match, it completes as far as they agree and lists them: "
    "<kbd>Up</kbd> / <kbd>Down</kbd> (or <kbd>Ctrl+P</kbd> / <kbd>Ctrl+N</kbd>) choose, <kbd>Enter</kbd> or "
    "<kbd>Tab</kbd> inserts, <kbd>Esc</kbd> or <kbd>Ctrl+G</kbd> closes; typing narrows the list.")
HOOKS = {"enable", "draw", "disable", "TITLE"}   # the code's hooks: highlighted as such
RENAMED_HOOKS = {"setup": "enable", "teardown": "disable"}   # their names before: refused at apply, with a note

# The editor's keys: the Keys button's table (hover; click to keep it open). ^ is Ctrl.
KEY_COLUMNS = ("Moving", "Editing", "Code")
KEY_HELP = (
    ("<kbd>Ctrl+A</kbd> <kbd>Ctrl+E</kbd>: Start / End of line", "<kbd>Ctrl+K</kbd>: Kill to end of line", "<kbd>Ctrl+Enter</kbd>: Apply"),
    ("<kbd>Ctrl+F</kbd> <kbd>Ctrl+B</kbd>: Forward / Back a character", "<kbd>Ctrl+D</kbd>: Delete next character", "<kbd>Ctrl+O</kbd>: Open a line"),
    ("<kbd>Ctrl+N</kbd> <kbd>Ctrl+P</kbd> <kbd>↓</kbd> <kbd>↑</kbd>: Next / Previous line",
     "<kbd>Alt+D</kbd> <kbd>Alt+Backspace</kbd>: Kill next/prev word", "<kbd>Tab</kbd>: Complete / Indent"),
    ("<kbd>Alt+F</kbd> <kbd>Alt+B</kbd>: Forward / Back a word", "<kbd>Ctrl+_</kbd>: Undo", "<kbd>Shift+Tab</kbd>: Dedent"),
    ("<kbd>Ctrl+T</kbd>: Transpose", "<kbd>Ctrl+C</kbd> <kbd>Ctrl+V</kbd>: Copy selection / Paste",
     "<kbd>Ctrl+G</kbd>: Cancel (selection, hint, list)"),
    ("<kbd>Ctrl+=</kbd> <kbd>Ctrl+-</kbd> <kbd>Ctrl+0</kbd>: Font size", "", ""))


class CodeEditor:
    TAB = 4

    def __init__(self) -> None:
        self.font: Any = None
        self.font_size = float(MONO_SIZE)
        self.line_numbers = True
        self.error_line: Optional[int] = None    # 1-based, marked in red
        self.kill_buffer = ""                    # the last kill(s): repeated kills add to it, and it is copied
        self.last_cmd: Optional[str] = None
        self.goal_col: Optional[int] = None
        self.pending: Optional[str] = None       # this frame's command, run in the callback
        self.next_cmd: Optional[str] = None      # a command for the next frame (see read_only_frame)
        self.read_only_frame = False             # this frame, the InputText ignores keys (we act next frame)
        self.active = False
        self.line, self.col = 1, 1               # the cursor, 1-based (while active)
        self.names: dict[str, str] = {}          # name -> highlight kind (the canvas's: see Canvas.NAMES)
        self._hl_source: Optional[str] = None
        self._hl: list[list[tuple[int, int, str]]] = []
        # code assistance (devel.code_assist)
        self.namespace_fn: Optional[Callable[[], dict]] = None   # names the code can use, for hints/completion
        self.hints = True                        # signature hints while typing a call
        self.hint_hidden = False                 # hidden (^G) until the next call
        self.hint_name = ""
        self.hint_visible = False                # a hint was drawn last frame
        self.sig_cache: dict[str, Optional[code_assist.Signature]] = {}   # cleared when the code changes
        self.text = ""                           # the text and cursor (character index), as of the callback
        self.cursor = 0
        self.popup: list[str] = []               # completion candidates (full dotted names) while the list is open
        self.popup_view: list[str] = []          # ... those still matching what is typed
        self.popup_sel = 0
        self.popup_line = 0

    # ---- keys -----------------------------------------------------------------------

    def read_keys(self, owner: int, wid: int) -> None:
        """This frame's editor command, from the keys pressed (before the InputText, id wid, sees them)."""
        self.pending = None
        self.read_only_frame = False
        if not self.active:
            self.next_cmd = None
            return
        if self.next_cmd is not None:
            self.pending, self.next_cmd = self.next_cmd, None
            return
        io = imgui.get_io()
        K = imgui.Key
        ctrl, alt, shift = io.key_ctrl, io.key_alt, io.key_shift
        lock = imgui.internal.InputFlagsPrivate_.lock_this_frame
        if imgui.is_key_pressed(K.escape, False):
            imgui.internal.set_key_owner(K.escape, owner, lock)     # (not ImGui's revert-the-text)
            self.close_popup()
            return
        if self.popup_view:                                         # the completion list has the keys
            nav = ((K.up_arrow, -1), (K.down_arrow, 1)) + (((K.p, -1), (K.n, 1)) if ctrl else ())
            for key, step in nav:
                if (key in (K.p, K.n) or not ctrl) and imgui.is_key_pressed(key):
                    imgui.internal.set_key_owner(key, owner, lock)
                    self.popup_sel = (self.popup_sel + step) % len(self.popup_view)
                    return
            for key in (K.enter, K.keypad_enter, K.tab):
                if not ctrl and imgui.is_key_pressed(key):
                    imgui.internal.set_key_owner(key, owner, lock)
                    self.pending = "accept_completion"
                    return
            if ctrl and imgui.is_key_pressed(K.g):
                imgui.internal.set_key_owner(K.g, owner, lock)
                self.close_popup()
                return
        if ctrl and shift and imgui.is_key_pressed(K.minus):        # ^_: ImGui's own undo
            imgui.internal.set_key_owner(K.minus, owner, lock)
            clipboard.undo(wid)
            self.last_cmd = None                                    # (a later kill starts afresh)
            return
        if self.hint_visible and ctrl and imgui.is_key_pressed(K.g, False):
            self.hint_hidden = True                                 # (and ^G's keyboard_quit, below)
        if ctrl and not alt:
            for key, cmd in ((K.f, "forward_char"), (K.b, "backward_char"), (K.n, "next_line"),
                             (K.p, "previous_line"), (K.a, "beginning_of_line"), (K.e, "end_of_line"),
                             (K.d, "delete_char"), (K.k, "kill_line"), (K.o, "open_line"),
                             (K.t, "transpose_chars"), (K.g, "keyboard_quit")):
                if imgui.is_key_pressed(key):
                    imgui.internal.set_key_owner(key, owner, lock)     # (not ImGui's select all)
                    self.pending = cmd
                    return
        if alt and not ctrl:
            for key, cmd in ((K.f, "forward_word"), (K.b, "backward_word"), (K.d, "kill_word"),
                             (K.backspace, "backward_kill_word")):
                if imgui.is_key_pressed(key):
                    imgui.internal.set_key_owner(key, owner, lock)
                    if key == K.backspace:
                        # ImGui owns Backspace in an active field (and would delete a character first): it
                        # ignores this frame's keys, and the word is killed on the next frame.
                        self.read_only_frame = True
                        self.next_cmd = cmd
                    else:
                        self.pending = cmd
                    return
        if not ctrl and not alt:
            if imgui.is_key_pressed(K.tab):
                self.pending = "dedent" if shift else "indent"
            elif imgui.is_key_pressed(K.enter) or imgui.is_key_pressed(K.keypad_enter):
                self.pending = "newline_indent"

    # ---- the callback: the commands ---------------------------------------------------

    def callback(self, d: Any) -> int:
        text: str = d.buf
        raw = text.encode("utf-8")
        i = len(raw[:d.cursor_pos].decode("utf-8", "ignore"))
        cmd, self.pending = self.pending, None
        if cmd:
            i = self.run(cmd, d, text, i)
            text = d.buf
        elif text != self.text:                      # typed: a later kill starts afresh
            self.last_cmd = None
        ls = text.rfind("\n", 0, i) + 1
        self.line, self.col = text.count("\n", 0, i) + 1, i - ls + 1
        self.text, self.cursor = text, i
        return 0

    @staticmethod
    def _b(text: str, i: int) -> int:
        return len(text[:i].encode("utf-8"))

    def run(self, cmd: str, d: Any, text: str, i: int) -> int:
        n = len(text)

        def bol(k: int) -> int:
            return text.rfind("\n", 0, k) + 1

        def eol(k: int) -> int:
            e = text.find("\n", k)
            return n if e < 0 else e

        def delete(a: int, b: int) -> None:
            nonlocal text
            if b > a:
                d.delete_chars(self._b(text, a), self._b(text, b) - self._b(text, a))
                text = text[:a] + text[b:]

        def insert(a: int, s: str) -> None:
            nonlocal text
            if s:
                d.insert_chars(self._b(text, a), s)
                text = text[:a] + s + text[a:]

        def word_end(k: int) -> int:
            while k < len(text) and not (text[k].isalnum() or text[k] == "_"):
                k += 1
            while k < len(text) and (text[k].isalnum() or text[k] == "_"):
                k += 1
            return k

        def word_start(k: int) -> int:
            while k > 0 and not (text[k - 1].isalnum() or text[k - 1] == "_"):
                k -= 1
            while k > 0 and (text[k - 1].isalnum() or text[k - 1] == "_"):
                k -= 1
            return k

        def kill(a: int, b: int, prepend: bool = False) -> None:
            killed = text[a:b]
            if self.last_cmd in ("kill_line", "kill_word", "backward_kill_word"):
                self.kill_buffer = killed + self.kill_buffer if prepend else self.kill_buffer + killed
            else:
                self.kill_buffer = killed
            if self.kill_buffer:
                imgui.set_clipboard_text(self.kill_buffer)
            delete(a, b)

        if cmd not in ("next_line", "previous_line"):
            self.goal_col = None
        if cmd == "forward_char":
            i = min(i + 1, n)
        elif cmd == "backward_char":
            i = max(i - 1, 0)
        elif cmd in ("next_line", "previous_line"):
            ls = bol(i)
            if self.goal_col is None:
                self.goal_col = i - ls
            if cmd == "next_line":
                le = eol(i)
                if le < n:
                    i = min(le + 1 + self.goal_col, eol(le + 1))
            elif ls > 0:
                pls = bol(ls - 1)
                i = min(pls + self.goal_col, ls - 1)
        elif cmd == "beginning_of_line":
            i = bol(i)
        elif cmd == "end_of_line":
            i = eol(i)
        elif cmd == "forward_word":
            i = word_end(i)
        elif cmd == "backward_word":
            i = word_start(i)
        elif cmd == "delete_char":
            delete(i, min(i + 1, n))
        elif cmd == "kill_line":
            le = eol(i)
            kill(i, le if le > i else min(i + 1, n))
        elif cmd == "kill_word":
            kill(i, word_end(i))
        elif cmd == "backward_kill_word":
            a = word_start(i)
            kill(a, i, prepend=True)
            i = a
        elif cmd == "open_line":
            insert(i, "\n")
        elif cmd == "transpose_chars":
            if 0 < i:
                at_end = i == eol(i) or i == n
                a = i - 2 if at_end else i - 1
                if a >= 0 and a + 1 < len(text) and "\n" not in text[a:a + 2]:
                    pair = text[a:a + 2]
                    delete(a, a + 2)
                    insert(a, pair[::-1])
                    i = a + 2
        elif cmd == "keyboard_quit":
            pass
        elif cmd == "indent":                        # ImGui has just inserted a '\t': complete, or spaces instead
            if i > 0 and text[i - 1] == "\t":
                delete(i - 1, i)
                i -= 1
                token = code_assist.token_before(text[bol(i):i])
                if token:
                    i = self.complete(token, delete, insert, i)
                    text = d.buf
                else:
                    spaces = self.TAB - (i - bol(i)) % self.TAB
                    insert(i, " " * spaces)
                    i += spaces
        elif cmd == "accept_completion":
            token = code_assist.token_before(text[bol(i):i])
            if self.popup_view and token:
                choice = self.popup_view[self.popup_sel % len(self.popup_view)]
                delete(i - len(token), i)
                insert(i - len(token), choice)
                i += len(choice) - len(token)
            self.close_popup()
        elif cmd == "dedent":
            ls = bol(i)
            k = 0
            while k < self.TAB and ls + k < len(text) and text[ls + k] == " ":
                k += 1
            delete(ls, ls + k)
            i = max(ls, i - k)
        elif cmd == "newline_indent":                # ImGui has just inserted the '\n'
            if i > 0 and text[i - 1] == "\n":
                prev = text[bol(i - 1):i - 1]
                indent = len(prev) - len(prev.lstrip(" "))
                code = prev.split("#", 1)[0].rstrip()
                if code.endswith(":"):
                    indent += self.TAB
                elif code.strip().split(" ", 1)[0] in ("return", "pass", "break", "continue", "raise"):
                    indent = max(0, indent - self.TAB)
                insert(i, " " * indent)
                i += indent
        self.last_cmd = cmd
        d.cursor_pos = self._b(text, i)
        d.selection_start = d.selection_end = d.cursor_pos
        return i

    # ---- drawing ----------------------------------------------------------------------

    # ---- code assistance: completion and signature hints --------------------------------

    def namespace(self) -> dict:
        return self.namespace_fn() if self.namespace_fn is not None else {}

    def complete(self, token: str, delete: Callable[[int, int], None], insert: Callable[[int, str], None],
                 i: int) -> int:
        """Tab after a name: complete it -- the one match, else as far as the matches agree, and list them."""
        matches = code_assist.complete(token, self.namespace())
        if not matches:
            return i
        common = os.path.commonprefix(matches) if len(matches) > 1 else matches[0]
        if len(common) > len(token):
            delete(i - len(token), i)
            insert(i - len(token), common)
            i += len(common) - len(token)
        if len(matches) > 1:
            self.popup = self.popup_view = matches
            self.popup_sel, self.popup_line = 0, self.line
        return i

    def close_popup(self) -> None:
        self.popup = self.popup_view = []

    def update_popup(self) -> None:
        """Keep the list to what still matches what is typed; close it when nothing does."""
        if not self.popup:
            return
        line_start = self.text.rfind("\n", 0, self.cursor) + 1
        token = code_assist.token_before(self.text[line_start:self.cursor])
        view = [m for m in self.popup if token and m.startswith(token)]
        if not self.active or not view or self.text.count("\n", 0, self.cursor) + 1 != self.popup_line:
            self.close_popup()
            return
        if view != self.popup_view:
            self.popup_view, self.popup_sel = view, 0

    def cursor_screen_pos(self, x0: float, y0: float, fs: float) -> tuple[float, float]:
        line_start = self.text.rfind("\n", 0, self.cursor) + 1
        return x0 + self.text_width(self.text[line_start:self.cursor]), y0 + (self.line - 1) * fs

    def draw_popup(self, x0: float, y0: float, fs: float, colors: dict[str, int]) -> None:
        line_start = self.text.rfind("\n", 0, self.cursor) + 1
        token = code_assist.token_before(self.text[line_start:self.cursor])
        prefix = token.rsplit(".", 1)[0] + "." if "." in token else ""
        x = x0 + self.text_width(self.text[line_start:self.cursor - len(token) + len(prefix)])
        y = y0 + self.line * fs + 2
        imgui.set_next_window_pos(V2(x - imgui.get_style().window_padding.x, y), imgui.Cond_.always)
        if not imgui.begin_tooltip():
            return
        shown = 10
        n = len(self.popup_view)
        first = min(max(0, self.popup_sel - shown // 2), max(0, n - shown))
        dl = imgui.get_window_draw_list()
        for k in range(first, min(n, first + shown)):
            name = self.popup_view[k][len(prefix):]
            if k == self.popup_sel:
                p = imgui.get_cursor_screen_pos()
                w = max(imgui.calc_text_size(name).x, 120)
                dl.add_rect_filled(V2(p.x - 3, p.y), V2(p.x + w + 3, p.y + imgui.get_text_line_height()),
                                   imgui.get_color_u32(imgui.Col_.header_active))
            imgui.text_unformatted(name)
        if n > shown:
            imgui.text_disabled(f"{self.popup_sel + 1} of {n}")
        imgui.end_tooltip()

    def draw_hint(self, x0: float, y0: float, fs: float, colors: dict[str, int], top: float) -> None:
        """The signature of the call being typed, its current parameter highlighted, above the cursor."""
        self.hint_visible = False
        if not (self.hints and self.active) or self.popup_view:
            return
        start = self.cursor
        for _ in range(40):                                   # the call may start a few lines up
            start = self.text.rfind("\n", 0, max(start - 1, 0))
            if start < 0:
                start = 0
                break
        ctx = code_assist.call_context(self.text[start:self.cursor])
        if ctx is None or ctx.name != self.hint_name:          # left the call (or a new one): show again
            self.hint_hidden = False
            self.hint_name = ctx.name if ctx else ""
        if ctx is None or self.hint_hidden:
            return
        sig = self.sig_cache[ctx.name] if ctx.name in self.sig_cache \
            else code_assist.signature(ctx.name, self.namespace(), self.sig_cache)
        if sig is None:
            return
        x, y = self.cursor_screen_pos(x0, y0, fs)
        if y - top > 5 * fs:                                  # above the cursor's line
            imgui.set_next_window_pos(V2(x, y - 2), imgui.Cond_.always, V2(0.0, 1.0))
        else:                                                 # near the top of the editor: below it
            imgui.set_next_window_pos(V2(x, y + fs + 2), imgui.Cond_.always, V2(0.0, 0.0))
        if not imgui.begin_tooltip():
            return
        self.hint_visible = True
        max_w = min(fs * 45, max(200.0, imgui.get_io().display_size.x - x - 20))
        imgui.push_text_wrap_pos(imgui.get_cursor_pos_x() + max_w)
        if sig.params is not None:
            cur = code_assist.current_param(sig.params, ctx)
            hl_color = imgui.color_convert_u32_to_float4(colors["hook"])
            pieces: list[tuple[str, Any]] = [(ctx.name + "(", None)]
            for k, prm in enumerate(sig.params):
                pieces.append((prm.text + (", " if k < len(sig.params) - 1 else ""), hl_color if k == cur else None))
            pieces.append((")" + (f" -> {sig.ret}" if sig.ret else ""), None))
            self.flow(pieces, max_w)
            if sig.overloads:
                imgui.text_disabled(f"(+{sig.overloads} more overload{'s' if sig.overloads > 1 else ''})")
        if sig.doc:
            if sig.params is not None:
                imgui.separator()
            imgui.text_unformatted(sig.doc)
        imgui.pop_text_wrap_pos()
        imgui.end_tooltip()

    @staticmethod
    def flow(pieces: list[tuple[str, Any]], max_w: float) -> None:
        """Lay text pieces out left to right, wrapping (indented) between pieces."""
        start_x = imgui.get_cursor_pos_x()
        indent = imgui.calc_text_size("    ").x
        x = 0.0
        for k, (text, color) in enumerate(pieces):
            w = imgui.calc_text_size(text).x
            if k:
                if x + w > max_w:
                    x = indent
                    imgui.set_cursor_pos_x(start_x + indent)
                else:
                    imgui.same_line(0, 0)
            if color is None:
                imgui.text_unformatted(text)
            else:
                imgui.text_colored(color, text)
            x += w

    @staticmethod
    def text_width(s: str) -> float:
        return hl.text_width(s)

    @staticmethod
    def palette() -> dict[str, int]:
        return hl.palette(hl.is_light(imgui.get_style().color_(imgui.Col_.frame_bg)))

    def draw(self, label: str, text: str, size: Any) -> tuple[bool, str]:
        """The editor: -> (Ctrl+Enter pressed, text)."""
        if self.font is not None:
            imgui.push_font(self.font, self.font_size)
        try:
            return self._draw(label, text, size)
        finally:
            if self.font is not None:
                imgui.pop_font()

    def _draw(self, label: str, text: str, size: Any) -> tuple[bool, str]:
        parent = imgui.internal.get_current_window()
        wid = imgui.get_id(label)
        self.read_keys(imgui.get_id(label + "##keys"), wid)
        fs = imgui.get_font_size()
        style = imgui.get_style()

        gutter = 0.0
        if self.line_numbers:
            gutter = imgui.calc_text_size(str(max(text.count("\n") + 1, 99))).x + 2 * style.frame_padding.x
            imgui.dummy(V2(gutter, size.y))
            imgui.same_line(0, 0)

        imgui.push_style_color(imgui.Col_.text, 0)          # ImGui's text: transparent (drawn over below)
        flags = IT.allow_tab_input | IT.enter_returns_true | IT.callback_always
        if self.read_only_frame:
            flags |= IT.read_only
        validated, text = imgui.input_text_multiline(label, text, size, flags, self.callback)
        imgui.pop_style_color()
        self.active = imgui.is_item_active()
        if not self.active:
            self.pending = None

        child = imgui.internal.find_window_by_name(f"{parent.name}/{label}_{wid & 0xFFFFFFFF:08X}")
        if child is None:
            return validated, text
        state = imgui.internal.get_input_text_state(wid) if self.active else None
        scroll_x = state.scroll.x if state is not None else 0.0
        x0 = child.pos.x + style.frame_padding.x - scroll_x
        y0 = child.pos.y + style.frame_padding.y - child.scroll.y
        clip = child.inner_clip_rect
        lines = text.split("\n")
        first = max(0, int((clip.min.y - y0) // fs))
        last = min(len(lines), int((clip.max.y - y0) // fs) + 1)

        dl = child.draw_list
        dl.push_clip_rect(clip.min, clip.max, False)
        right = clip.max.x
        if self.active:                                     # the cursor's line
            y = y0 + (self.line - 1) * fs
            dl.add_rect_filled(V2(clip.min.x, y), V2(right, y + fs), imgui.get_color_u32(imgui.Col_.text, 0.06))
        if self.error_line and first < self.error_line <= last:
            y = y0 + (self.error_line - 1) * fs
            dl.add_rect_filled(V2(clip.min.x, y), V2(right, y + fs), imgui.get_color_u32(V4(1.0, 0.25, 0.2, 0.22)))
        if text != self._hl_source:
            self._hl_source, self._hl = text, hl.highlight(text, self.names)
        colors = self.palette()
        plain = imgui.get_color_u32(imgui.Col_.text)
        font = imgui.get_font()
        for n in range(first, last):
            if lines[n]:
                hl.draw_line(dl, x0, y0 + n * fs, lines[n], self._hl[n] if n < len(self._hl) else (),
                             colors, plain, right)
        dl.pop_clip_rect()

        if self.line_numbers:                               # the gutter, in the parent window
            pdl = imgui.get_window_draw_list()
            gx = child.pos.x - gutter
            pdl.push_clip_rect(V2(gx, clip.min.y), V2(child.pos.x, clip.max.y), True)
            dim = imgui.get_color_u32(imgui.Col_.text_disabled)
            red = imgui.get_color_u32(V4(1.0, 0.4, 0.35, 1.0))
            cur = imgui.get_color_u32(imgui.Col_.text)
            for n in range(first, last):
                s = str(n + 1)
                w = imgui.calc_text_size(s).x
                col = red if n + 1 == self.error_line else cur if (self.active and n + 1 == self.line) else dim
                pdl.add_text(font, fs, V2(child.pos.x - style.frame_padding.x - w, y0 + n * fs), col, s)
            pdl.pop_clip_rect()

        self.update_popup()
        if self.popup_view:
            self.draw_popup(x0, y0, fs, colors)
        self.draw_hint(x0, y0, fs, colors, clip.min.y)
        return validated, text


# ---------------------------------------------------------------------------------------
# The live program
# ---------------------------------------------------------------------------------------
def can_call(fn: Callable, nargs: int) -> bool:
    """fn can be called with nargs positional arguments."""
    try:
        inspect.signature(fn).bind(*([None] * nargs))
    except TypeError:
        return False
    return True


def draw_form(fn: Callable) -> Optional[str]:
    """How draw() is called: "plain", draw(windowID, refCon); "self", method-style, draw(state, windowID, refCon)
    -- exactly three positional parameters (no *args); None: neither."""
    try:
        params = inspect.signature(fn).parameters.values()
    except ValueError:                           # (no signature to inspect: give it the benefit of the doubt)
        return "plain"
    kinds = [p.kind for p in params]
    positional = [k for k in kinds if k in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)]
    if len(positional) == 3 and inspect.Parameter.VAR_POSITIONAL not in kinds and can_call(fn, 3):
        return "self"
    return "plain" if can_call(fn, 2) else None


def hook_form(fn: Callable) -> Optional[str]:
    """How enable() / disable() is called: "plain", fn(); "self", method-style, fn(state); None: neither."""
    try:
        if can_call(fn, 0):
            return "plain"
        return "self" if can_call(fn, 1) else None
    except ValueError:
        return "plain"


DRAW_FORMS = "def draw(windowID, refCon): or, method-style, def draw(self, windowID, refCon): (self is state)"


def first_line(fn: Any) -> Optional[int]:
    """The line of fn's def (for the error line), if it has one."""
    return getattr(getattr(fn, "__code__", None), "co_firstlineno", None)


class State(types.SimpleNamespace):
    """The user code's `state`: kept across applies."""

    def default(self, **values: Any) -> None:
        """Set each value only if it is not set yet."""
        for k, v in values.items():
            if k not in self.__dict__:
                setattr(self, k, v)


class Canvas:
    """A live-coding canvas: the editor window's draw (draw), the display window's draw (display_draw), and
    the code between them. The windows themselves are made by the plugin (or by imgui_standalone):
    open_display() is how the editor asks for the display window, and display_win is that window once open.

    A base class: a canvas (ImguiCanvas, PanelCanvas) sets the class attributes below, and provides
    namespace() -- what its code sees -- and display_draw(), which runs the code's draw()."""

    NAME = "Canvas"                  # menu item / window titles
    TAG = "[Canvas]"                 # log lines
    SLUG = "canvas"                  # the code's module name, and its file names in tracebacks (<canvas-N>)
    SKETCH_SUBDIR = "XPPython3_Canvas"   # sketches, autosave and prefs, in Output/preferences ...
    SKETCH_ENV = "CANVAS_DIR"        # ... or here, if set (test runs: not the sim's)
    EXAMPLES: dict[str, str] = {"Empty": "def draw(windowID, refCon):\n    pass\n"}   # the Examples menu
    DEFAULT_EXAMPLE = "Empty"        # the text the first time (no autosave yet)
    INJECTED: set[str] = set()       # the names namespace() gives the code (highlighted)
    HINTS_NAMES = ""                 # the Hints tooltip's paragraph about those names
    UNBALANCED = "push / pop calls"  # the status line's "-- unbalanced ..., recovered" (what draw() left open)

    @classmethod
    def sketch_dir(cls) -> str:
        """Where autosave.py, prefs.json and Open... / Save... files live."""
        return os.environ.get(cls.SKETCH_ENV) or os.path.join(xp.getSystemPath(), "Output", "preferences",
                                                              cls.SKETCH_SUBDIR)

    def namespace(self) -> dict:
        """What the code sees (a fresh dict for each apply); a canvas adds its own names."""
        return {"__name__": self.SLUG, "__builtins__": __builtins__,
                "math": math, "time": time, "random": random,
                "state": self.state, "print": self.print_, "log": self.print_}

    def display_draw(self, _windowID: Any = None, _refCon: Any = None) -> None:
        """The display window's draw callback: runs the code's draw(windowID, refCon) (a canvas provides it)."""
        raise NotImplementedError

    def __init__(self, open_display: Optional[Callable[[], None]] = None, theme: Optional[SharedTheme] = None) -> None:
        self.open_display = open_display
        self.theme = theme
        self.win: Any = None                     # the editor window
        self.display_win: Any = None             # the display window
        self.ready = False
        self.mono: Any = None
        self.keys_font: Any = None               # the key table's: Roboto + DejaVu Sans (for the arrows)
        self.editor = CodeEditor()
        self.editor.namespace_fn = self.assist_namespace
        self.editor.names = {**{n: "injected" for n in self.INJECTED | {"math", "time", "random", "state", "log"}},
                             **{n: "hook" for n in HOOKS}}

        self.source = ""                         # the editor's text
        self.applied_source: Optional[str] = None
        self.buffer_gen = 0                      # bumped when the text is replaced (example, file): a new widget id
        self.refocus = False
        self.dirty_at: Optional[float] = None    # when the text last changed, if not applied since
        self.auto_apply = True

        self.gen = 0                             # each compile gets its own file name, for tracebacks
        self.ns: Optional[dict] = None           # the running code's module namespace
        self.draw_fn: Optional[Callable] = None
        self.draw_self = False                   # draw() is method-style: draw(state, windowID, refCon)
        self.running_file: Optional[str] = None
        self.state = State()
        self.applied_at: Optional[float] = None

        self.error: Optional[str] = None         # the status line's error (compile/exec/enable/draw)
        self.error_line: Optional[int] = None
        self.draw_error: Optional[str] = None    # draw() raised: paused until the next apply / Retry
        self.draw_error_status: tuple[Optional[str], Optional[int]] = (None, None)   # its status line, error line
        self.warning: Optional[str] = None       # draw() left a stack (push / pop ...) unbalanced
        self.output: collections.deque = collections.deque(maxlen=OUTPUT_LINES)
        self.output_scroll = False
        self.show_output = True                  # the Output toggle (remembered)
        self.show_keys = False                   # the key table pinned open (remembered)
        self.font_scale = 1.0                    # ^= ^- ^0 (remembered)
        self.zoom_note_at: Optional[float] = None   # when the font size last changed (a brief note shows it)
        self.footer_h: Optional[float] = None    # the key table + toolbar's height, measured each frame

        self.open_dialog = False
        self.save_dialog = False
        self.current_file = ""

        self.load_prefs()
        self.source = self.load_autosave() or self.EXAMPLES[self.DEFAULT_EXAMPLE]
        self.apply()

    # ---- files ----------------------------------------------------------------------

    def autosave_path(self) -> str:
        return os.path.join(self.sketch_dir(), "autosave.py")

    def prefs_path(self) -> str:
        return os.path.join(self.sketch_dir(), "prefs.json")

    def load_prefs(self) -> None:
        """The theme (by name: the list may change), whether the output pane is shown, whether the key
        table is pinned open, Hints, and the font size."""
        try:
            with open(self.prefs_path(), encoding="utf-8") as f:
                prefs = json.load(f)
            name = prefs.get("theme")
            self.show_keys = bool(prefs.get("keys", False))
            self.show_output = bool(prefs.get("output", True))
            self.editor.hints = bool(prefs.get("hints", True))
            self.font_scale = min(max(float(prefs.get("fontScale", 1.0)), FONT_SCALES[0]), FONT_SCALES[1])
        except (OSError, ValueError, AttributeError):
            return
        if self.theme is not None and name in THEME_NAMES:
            self.theme.set(THEME_NAMES.index(name))

    def save_prefs(self) -> None:
        prefs: dict[str, Any] = {"keys": self.show_keys, "output": self.show_output, "hints": self.editor.hints,
                                 "fontScale": self.font_scale}
        if self.theme is not None and 0 <= self.theme.index < len(THEME_NAMES):
            prefs["theme"] = THEME_NAMES[self.theme.index]
        self.write_file(self.prefs_path(), json.dumps(prefs))

    def load_autosave(self) -> Optional[str]:
        try:
            with open(self.autosave_path(), encoding="utf-8") as f:
                return f.read()
        except OSError:
            return None

    def write_file(self, path: str, text: str) -> bool:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            return True
        except OSError as e:
            self.print_(f"could not write {path}: {e}")
            return False

    def autosave(self) -> None:
        self.write_file(self.autosave_path(), self.source)

    def replace_source(self, text: str, why: str) -> None:
        """New editor text from outside the widget (example, file): the widget gets a new id, since an active
        InputText keeps its own copy of the text."""
        self.source = text
        self.buffer_gen += 1
        self.print_(why)
        self.apply()

    # ---- output ---------------------------------------------------------------------

    def print_(self, *args: Any, sep: str = " ", end: str = "\n", **_kw: Any) -> None:
        text = sep.join(str(a) for a in args) + (end if end != "\n" else "")
        for line in text.split("\n"):
            self.output.append(line)
        self.output_scroll = True

    # ---- compile / apply ------------------------------------------------------------

    def assist_namespace(self) -> dict:
        """What hints and completion know: the code's own names (imgui, xp, state, ...), the running code's
        globals, and the names the editor's text defines (not yet applied: names only)."""
        ns = self.namespace()
        if self.ns:
            ns.update((k, v) for k, v in self.ns.items() if not k.startswith("__"))
        for name in code_assist.names_in_source(self.source):
            ns.setdefault(name, code_assist.Unknown())
        return ns

    @staticmethod
    def user_traceback(e: BaseException, filename: str) -> tuple[str, Optional[int]]:
        """The traceback from the first frame in the user's code on (the plugin's own frames are noise),
        and the last line of the user's code in it."""
        tb = e.__traceback__
        while tb is not None and tb.tb_frame.f_code.co_filename != filename:
            tb = tb.tb_next
        line = None
        t = tb
        while t is not None:
            if t.tb_frame.f_code.co_filename == filename:
                line = t.tb_lineno
            t = t.tb_next
        lines = "".join(traceback.format_exception(type(e), e, tb)).rstrip().split("\n")
        text = "\n".join(ln for ln in lines if ln.strip(" ~^"))   # (no ~~^~~ markers: proportional font)
        return text, line

    def set_error(self, msg: str, line: Optional[int] = None) -> None:
        self.error, self.error_line = msg, line
        self.print_(msg)

    def apply(self, auto: bool = False) -> bool:
        """Compile and run the editor's text; on success it replaces the running code. On failure the
        running code (if any) keeps running."""
        self.dirty_at = None
        src = self.source.expandtabs(4)
        self.gen += 1
        filename = f"<{self.SLUG}-{self.gen}>"
        linecache.cache[filename] = (len(src), None, src.splitlines(True), filename)
        if not auto:
            self.autosave()

        def drop() -> None:
            linecache.cache.pop(filename, None)

        try:
            code = compile(src, filename, "exec")
        except SyntaxError as e:
            drop()
            self.set_error(f"{type(e).__name__}, line {e.lineno}: {e.msg}", e.lineno)
            return False
        ns = self.namespace()
        try:
            exec(code, ns)  # pylint: disable=exec-used
        except Exception as e:  # pylint: disable=broad-except
            text, line = self.user_traceback(e, filename)
            drop()
            self.set_error(f"while running the module, line {line}: {type(e).__name__}: {e}\n{text}", line)
            return False
        draw = ns.get("draw")
        if not callable(draw):
            drop()
            self.set_error("the code must define draw(windowID, refCon)")
            return False
        form = draw_form(draw)
        if form is None:
            drop()
            self.set_error(f"draw() must be {DRAW_FORMS} -- the parameters required even if unused", first_line(draw))
            return False
        for old, new in RENAMED_HOOKS.items():
            fn = ns.get(old)
            if callable(fn):
                drop()
                self.set_error(f"{old}() is now {new}() -- as a plugin's XPlugin{new.capitalize()}(): rename it",
                               first_line(fn))
                return False
        for hook in ("enable", "disable"):
            fn = ns.get(hook)
            if callable(fn) and hook_form(fn) is None:
                drop()
                self.set_error(f"{hook}() must take no parameters, or, method-style, one: def {hook}(self): "
                               "(self is state)", first_line(fn))
                return False

        self.call_disable()                                  # the old code's last call
        if self.running_file:
            linecache.cache.pop(self.running_file, None)
        self.ns, self.draw_fn, self.running_file = ns, draw, filename
        self.draw_self = form == "self"
        self.editor.sig_cache.clear()                        # its definitions may have changed
        self.applied_source = self.source
        self.applied_at = time.time()
        self.error = self.error_line = self.draw_error = self.warning = None
        if auto:
            self.autosave()
        self.call_hook("enable")
        self.update_title()
        return True

    def call_hook(self, name: str) -> None:
        if not self.ns:
            return
        fn = self.ns.get(name)
        if not callable(fn):
            return
        try:
            if hook_form(fn) == "self":
                fn(self.state)                               # method-style: self is state
            else:
                fn()
        except Exception as e:  # pylint: disable=broad-except
            text, line = self.user_traceback(e, self.running_file or "")
            self.set_error(f"{name}() raised, line {line}: {type(e).__name__}: {e}\n{text}", line)

    def call_draw(self, windowID: Any, refCon: Any) -> None:
        """The running code's draw(): draw(windowID, refCon), or, method-style, draw(state, windowID, refCon)."""
        assert self.draw_fn is not None
        if self.draw_self:
            self.draw_fn(self.state, windowID, refCon)
        else:
            self.draw_fn(windowID, refCon)

    def call_disable(self) -> None:
        self.call_hook("disable")

    def reset_state(self) -> None:
        """disable() -- undoing what enable() did --, empty `state`, and enable() again."""
        self.call_disable()
        self.state.__dict__.clear()
        self.print_("state reset")
        self.draw_error = None
        self.call_hook("enable")

    def title(self) -> str:
        t = self.ns.get("TITLE") if self.ns else None
        return str(t) if t else self.NAME

    def update_title(self) -> None:
        if self.display_win is not None:
            try:
                self.display_win.setTitle(self.title())
            except Exception:  # pylint: disable=broad-except
                pass

    # ---- the display window ---------------------------------------------------------

    # ---- the editor window ----------------------------------------------------------

    def setup(self) -> None:
        if os.path.exists(MONO):
            self.mono = imgui.get_io().fonts.add_font_from_file_ttf(MONO, MONO_SIZE)
            self.editor.font = self.mono
        if os.path.exists(ROBOTO):
            atlas = imgui.get_io().fonts
            self.keys_font = atlas.add_font_from_file_ttf(ROBOTO, 16)
            dejavu = os.path.join(xp.getSystemPath(), "Resources", "fonts", "DejaVuSans.ttf")
            if os.path.exists(dejavu):              # (the arrows Roboto lacks: the key table's)
                cfg = imgui.ImFontConfig()
                cfg.merge_mode = True
                atlas.add_font_from_file_ttf(dejavu, 16, cfg)
        # Fonts for Markdown (the tooltips): without font roles, bold, italic and code show in the body font.
        atlas, R = imgui.get_io().fonts, typography.FontRole
        for role, name, size in ((R.bold, "Roboto-Bold.ttf", 16), (R.italic, "Roboto-Italic.ttf", 16),
                                 (R.bold_italic, "Roboto-BoldItalic.ttf", 16), (R.monospace, "RobotoMono-Regular.ttf", 15)):
            path = os.path.join(FONT_DIR, name)
            if os.path.exists(path):
                typography.set_font_role(role, atlas.add_font_from_file_ttf(path, size))
        self.ready = True

    def draw(self, _windowID: Any = None, _refCon: Any = None) -> None:
        if not self.ready:
            self.setup()
        clipboard.use_system()
        self.zoom_keys()
        s = self.font_scale
        self.editor.font_size = MONO_SIZE * s
        imgui.push_font(None, imgui.get_style().font_size_base * s)
        try:
            self.draw_contents()
        finally:
            imgui.pop_font()

    def zoom_keys(self) -> None:
        """^= / ^- change the font size by 10%, ^0 resets it (as in Console); ^_ (Shift) is undo, not ^-."""
        io = imgui.get_io()
        if not (io.key_ctrl and imgui.is_window_focused(imgui.FocusedFlags_.root_and_child_windows)):
            return
        K = imgui.Key
        step = None
        if imgui.is_key_pressed(K.equal) or imgui.is_key_pressed(K.keypad_add):
            step = 1
        elif (imgui.is_key_pressed(K.minus) and not io.key_shift) or imgui.is_key_pressed(K.keypad_subtract):
            step = -1
        elif imgui.is_key_pressed(K._0, False):  # pylint: disable=protected-access
            step = 0
        if step is not None:
            scale = 1.0 if step == 0 else round(self.font_scale + 0.1 * step, 2)
            self.font_scale = min(max(scale, FONT_SCALES[0]), FONT_SCALES[1])
            self.zoom_note_at = time.perf_counter()
            self.save_prefs()

    def draw_contents(self) -> None:
        self.status_line()
        if self.zoom_note_at is not None and time.perf_counter() - self.zoom_note_at < 1.5:
            imgui.set_tooltip(f"Font size {round(self.font_scale * 100)}%")

        # status line; editor; output pane (Output toggle); at the bottom: key table (if pinned), toolbar
        style = imgui.get_style()
        avail = imgui.get_content_region_avail()
        if self.footer_h is None:                            # first frame: estimate; afterwards, measured
            self.footer_h = imgui.get_frame_height_with_spacing()
        output_h = (imgui.get_frame_height_with_spacing()          # the pane's label row, then the pane
                    + 5 * imgui.get_text_line_height_with_spacing() + 2 * style.window_padding.y)
        editor_h = max(avail.y - (output_h + style.item_spacing.y if self.show_output else 0.0)
                       - self.footer_h - style.item_spacing.y, 80)

        if self.refocus:                                     # Ctrl+Enter deactivated the editor: back in it
            imgui.set_keyboard_focus_here()
            self.refocus = False
        self.editor.error_line = self.error_line if self.error else None
        validated, text = self.editor.draw(f"##source{self.buffer_gen}", self.source, V2(-1, editor_h))
        if text != self.source:
            self.source = text
            self.dirty_at = time.perf_counter()
        if validated:                                        # Ctrl+Enter
            self.apply()
            self.show_display()
            self.refocus = True
        elif (self.auto_apply and self.dirty_at is not None
              and time.perf_counter() - self.dirty_at > AUTO_APPLY_DELAY):
            self.apply(auto=True)

        if self.show_output:
            self.output_pane(output_h)
        y0 = imgui.get_cursor_pos_y()
        if self.show_keys:
            self.draw_key_table()
        self.toolbar()
        self.footer_h = imgui.get_cursor_pos_y() - y0
        self.file_dialogs()

    def flow(self, width: float, first: bool = False) -> None:
        """Before a toolbar item `width` wide: on the same row, if it fits; else on the next."""
        if first:
            return
        style = imgui.get_style()
        x = imgui.get_item_rect_max().x + style.item_spacing.x
        right = imgui.get_window_pos().x + imgui.get_window_width() - style.window_padding.x
        if x + width <= right:
            imgui.same_line()

    def float_right(self, total: float) -> None:
        """Before the first of a group of toolbar items `total` wide (gaps included): put the group at the
        right edge -- on the current row if it fits after what is there, else on a row of its own; if the
        window is narrower than the group, it starts a new row, left-aligned, and flow() wraps the rest."""
        style = imgui.get_style()
        win_x = imgui.get_window_pos().x
        right = imgui.get_window_width() - style.window_padding.x            # (window coordinates)
        after = imgui.get_item_rect_max().x - win_x + style.item_spacing.x   # just after the last item
        if after + total <= right:
            imgui.same_line()
            imgui.set_cursor_pos_x(right - total)
        elif total <= right - style.window_padding.x:
            imgui.set_cursor_pos_x(right - total)                            # (a new row: same_line() not called)

    @staticmethod
    def button_w(label: str) -> float:
        return imgui.calc_text_size(label.split("##")[0]).x + 2 * imgui.get_style().frame_padding.x

    @staticmethod
    def checkbox_w(label: str) -> float:
        style = imgui.get_style()
        return imgui.get_frame_height() + style.item_inner_spacing.x + imgui.calc_text_size(label).x

    @staticmethod
    def toggle_button(label: str, on: bool) -> bool:
        """A button shown pressed while `on` (as the Console's Editor / Keys); -> clicked."""
        if on:
            imgui.push_style_color(imgui.Col_.button, imgui.get_style_color_vec4(imgui.Col_.button_active))
        clicked = imgui.button(label)
        if on:
            imgui.pop_style_color()
        return clicked

    def draw_key_table(self, width: float = 0.0) -> None:
        """The key table: the window's width (pinned), or `width` -- in a tooltip, which sizes itself to its
        contents and would squeeze the wrapping columns to almost nothing."""
        if self.keys_font is not None:
            imgui.push_font(self.keys_font, imgui.get_font_size())
        try:
            self.draw_key_table_contents(width)
        finally:
            if self.keys_font is not None:
                imgui.pop_font()

    @staticmethod
    def draw_key_table_contents(width: float) -> None:
        if imgui.begin_table("##keys", len(KEY_COLUMNS), imgui.TableFlags_.sizing_stretch_same, V2(width, 0)):
            for title in KEY_COLUMNS:
                imgui.table_setup_column(title)
            imgui.table_headers_row()
            for row in KEY_HELP:
                imgui.table_next_row()
                for text in row:
                    imgui.table_next_column()
                    markdown.text_wrapped(text)    # (Markdown: <kbd> keycaps; wrapped in narrow columns)
            imgui.end_table()

    def toolbar(self) -> None:
        """One row, or more if the window is too narrow (flow())."""
        self.flow(self.button_w("Apply"), first=True)
        if imgui.button("Apply"):
            self.apply()
            self.show_display()
        tooltip.text_md("Run the editor's code in the display window (<kbd>Ctrl+Enter</kbd> in the editor); "
                        "reopens the display window if it was closed")

        self.flow(self.checkbox_w("Auto-apply"))
        _, self.auto_apply = imgui.checkbox("Auto-apply", self.auto_apply)
        tooltip.text_md(f"Apply **{AUTO_APPLY_DELAY:.1f} s** after you stop typing")

        self.flow(self.button_w("Revert"))
        unchanged = self.applied_source is None or self.applied_source == self.source
        imgui.begin_disabled(unchanged)
        if imgui.button("Revert"):
            self.revert()
        imgui.end_disabled()
        # (disabled when there is nothing to revert: ImGee's tooltip ignores disabled items, so the proxy form)
        tooltip.text_md_proxy("##revert_tip", imgui.is_item_hovered(imgui.HoveredFlags_.allow_when_disabled),
                              "Back to the code that is running")

        self.flow(110 * self.font_scale)
        imgui.set_next_item_width(110 * self.font_scale)
        if imgui.begin_combo("##examples", "Examples"):
            for name, src in self.EXAMPLES.items():
                if imgui.selectable(name, False)[0]:
                    self.replace_source(src, f"example: {name}")
            imgui.end_combo()
        self.flow(self.button_w("File..."))
        if imgui.button("File..."):
            widgets.open_popup_at_item("##file", anchor="above", align="left")   # (the toolbar is at the bottom)
        tooltip.text_md(f"Open or save a sketch (in `{self.sketch_dir()}`)")
        if widgets.begin_anchored_popup("##file"):
            if imgui.selectable("Open...", False)[0]:
                self.open_dialog = True
            if imgui.selectable("Save...", False)[0]:
                self.save_dialog = True
            imgui.end_popup()
        self.flow(self.button_w("Reset state"))
        if imgui.button("Reset state"):
            self.reset_state()
        tooltip.text_md("Run `disable()`, empty `state`, and run `enable()` again")
        # (A closed display window is reopened by Apply / Ctrl+Enter: see show_display().)

        # Hints, theme, Output, Keys, Help: floated to the right edge (the buttons above stay at the left)
        widths = [self.checkbox_w("Hints")] + ([150.0 * self.font_scale] if self.theme is not None else []) \
            + [self.button_w(label) for label in ("Output", "Keys", "Help")]
        self.float_right(sum(widths) + imgui.get_style().item_spacing.x * (len(widths) - 1))
        changed, self.editor.hints = imgui.checkbox("Hints", self.editor.hints)
        if changed:
            self.save_prefs()
        tips.long_md(HINTS_HELP + ("\n\n" + self.HINTS_NAMES if self.HINTS_NAMES else ""))   # (displayed twice as long)

        if self.theme is not None:
            self.flow(150.0 * self.font_scale)
            changed, idx = widgets.select_pulldown("##theme", self.theme.index, THEME_NAMES, THEME_TIPS,
                                                   150.0 * self.font_scale,
                                                   anchor="above")
            if changed:
                self.theme.set(idx)
                self.save_prefs()

        self.flow(self.button_w("Output"))
        if self.toggle_button("Output", self.show_output):
            self.show_output = not self.show_output
            self.save_prefs()
        tooltip.text_md("Show / hide the output pane: `print()`, `log()` and errors")

        self.flow(self.button_w("Keys"))
        pinned = self.show_keys
        if self.toggle_button("Keys", pinned):
            self.show_keys = not self.show_keys
            self.save_prefs()
        elif not pinned and imgui.is_item_hovered():
            width = imgui.get_window_width() - 2 * imgui.get_style().window_padding.x   # as wide as pinned
            imgui.begin_tooltip()
            self.draw_key_table(width)
            imgui.text_disabled("Click Keys to keep this table open.")
            imgui.end_tooltip()

        self.flow(self.button_w("Help"))
        if imgui.button("Help"):
            webbrowser.open(HELP_URL)
        tooltip.text_md("XPPython3 documentation (opens in your browser)")

    def status_line(self) -> None:
        if self.error:
            first = self.error.split("\n", 1)[0]
            imgui.text_colored(RED, first)
            if "\n" in self.error:
                tooltip.text_unformatted(self.error)          # a traceback: as is, not Markdown
            if self.ns is not None and self.draw_error is None:
                imgui.same_line()
                imgui.text_disabled("(the previous code is still running)")
        elif self.ns is not None:
            stamp = time.strftime("%H:%M:%S", time.localtime(self.applied_at or 0))
            imgui.text_colored(GREEN, f"Running: applied {stamp}")
            if self.warning:
                imgui.same_line()
                imgui.text_colored(AMBER, f"-- unbalanced {self.UNBALANCED}, recovered")
                tooltip.text_unformatted(self.warning)
            if self.applied_source != self.source:
                imgui.same_line()
                imgui.text_colored(AMBER, "-- edited since" + (" (auto-apply pending)" if self.dirty_at else ""))
        else:
            imgui.text_disabled("Nothing applied yet")
        if self.current_file:
            imgui.same_line()
            imgui.text_disabled(f"  {os.path.basename(self.current_file)}")
        if self.editor.active:
            where = f"Ln {self.editor.line}, Col {self.editor.col}"
            imgui.same_line(max(imgui.get_cursor_pos_x(), imgui.get_window_width() - imgui.calc_text_size(where).x - 16))
            imgui.text_disabled(where)

    def output_pane(self, height: float) -> None:
        """The output pane (while the Output toggle is on): its label row -- "Output", and Clear Output at the
        right -- then the pane; height is both."""
        imgui.align_text_to_frame_padding()
        imgui.text("Output")
        style = imgui.get_style()
        imgui.same_line(max(imgui.get_cursor_pos_x(), imgui.get_window_width() - style.window_padding.x
                            - self.button_w("Clear Output")))
        if imgui.button("Clear Output"):
            self.output.clear()
        height -= imgui.get_frame_height_with_spacing()
        if imgui.begin_child("##output", V2(-1, height), imgui.ChildFlags_.borders):
            if self.mono is not None:
                imgui.push_font(self.mono, (MONO_SIZE - 2) * self.font_scale)
            for line in self.output:
                imgui.text_unformatted(line)
            if self.mono is not None:
                imgui.pop_font()
            if self.output_scroll:
                imgui.set_scroll_here_y(1.0)
                self.output_scroll = False
        imgui.end_child()

    def file_dialogs(self) -> None:
        start = self.sketch_dir()
        if self.open_dialog or self.save_dialog:
            os.makedirs(start, exist_ok=True)
        if self.open_dialog:
            picked, self.open_dialog, path = widgets.open_file_dialog("Open Canvas file", True, start, ".py")
            if picked and path:
                try:
                    with open(path, encoding="utf-8") as f:
                        text = f.read()
                    self.current_file = path
                    self.replace_source(text, f"opened {path}")
                except OSError as e:
                    self.print_(f"could not read {path}: {e}")
        if self.save_dialog:
            name = os.path.basename(self.current_file) if self.current_file else "sketch.py"
            picked, self.save_dialog, path = widgets.save_file_dialog("Save Canvas file", True, start, name, ".py")
            if picked and path and self.write_file(path, self.source):
                self.current_file = path
                self.print_(f"saved {path}")

    # ---- the end --------------------------------------------------------------------

    def revert(self) -> None:
        """Back to the code that is running. An error from the edited code (it failed to compile, run, or set
        up, so it never replaced the running code) goes with the edit; one from the running code itself (its
        draw() raised: paused) stays."""
        self.source = self.applied_source or ""
        self.buffer_gen += 1
        self.dirty_at = None
        if self.draw_error is None:
            self.error = self.error_line = None
        else:
            self.error, self.error_line = self.draw_error_status    # the running code's own error, again
        self.print_("reverted to the running code")

    def show_display(self) -> None:
        """Reopen the display window if it has been closed (an explicit Apply; auto-apply leaves it closed)."""
        if self.display_win is None and self.open_display is not None:
            self.open_display()

    def display_closed(self) -> None:
        self.display_win = None

    def cleanup(self) -> None:
        self.autosave()
        self.call_disable()
