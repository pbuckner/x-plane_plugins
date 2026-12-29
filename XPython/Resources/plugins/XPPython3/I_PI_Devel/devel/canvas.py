"""Canvas -- live coding: edit the code, see a window change (part of I_PI_Devel).

The base of the canvases: ImGui Canvas (devel/imgui_canvas.py: the code draws with ImGui) and Panel Canvas
(devel/panel_canvas.py: with X-Plane's panel graphics). Each has two windows:

  * the editor: a multi-line Python editor (Python highlighting, line numbers, editing keys -- see KEY_HELP --
    and Python indenting), an Output strip (click: shows / hides the output pane; collapsed, it counts new
    lines) and, at the bottom, a status bar: what is running at the left; at the right [Revert] (only when
    there is something to revert to), File (Open / Save / Examples), a gear (Hints, theme, font size),
    ? (hover: the keys; click: pin them, documentation) and Apply, whose arrow has Auto-apply and Reset state
  * the display: a window whose draw function is the draw() you type in the editor

Press Ctrl+Enter in the editor (or the Apply button), or turn on Auto-apply (Apply's arrow), and the display window
runs the new code on its next frame. Ctrl+Enter and Apply also reopen the display window if it was closed.
The code is a small module, which may define:

    TITLE = "..."         the display window's title (optional)
    WIDTH = 480           the display window's size when it opens (optional: 480 x 420). Resizing the window
    HEIGHT = 420          doesn't change them (but see SCALE)
    TRANSLATE = True      Panel / OpenGL Canvas (optional, True): draw() with (0, 0) at the window's bottom-left
                          -- a transform around it. False: in X-Plane's coordinates, as a plugin's draw callback
                          (the window is where xp.getWindowGeometry(windowID) says)
    SCALE = False         (optional, False): True scales draw() by (width / WIDTH, height / HEIGHT), so its
                          coordinates stay a WIDTH x HEIGHT window's however it is resized (ImGui Canvas: its
                          ImGui drawing and drawAfter()), and the window keeps WIDTH : HEIGHT's proportions
    def enable(): ...     register / create what the code needs -- as a plugin's XPluginEnable (optional):
                          run after each successful apply (and Reset state) -- e.g. find datarefs, create a flight
                          loop (in a plugin, some of it, e.g. creating commands, would be in XPluginStart)
    def draw(windowID, refCon): ...
                          the display window's draw function: required, with these two parameters (as any
                          X-Plane / xp_imgui.Window draw callback's: the window's ID, and refCon -- STATE.refCon
                          if set, else None -- even if unused, and no others); called every frame. Also found
                          as myDraw, screenDraw(refCon), myScreenDraw(refCon), bezelDraw(r, g, b, refCon),
                          myBezelDraw(r, g, b, refCon), before(deviceID, isBefore, refCon) or after(deviceID,
                          isBefore, refCon) -- draw, if defined, else the first of these; each called with its
                          own parameters (r, g, b: 1.0; deviceID: the window's ID; isBefore: 1 for before, 0 for
                          after), so code written for a plugin or a device runs as is
    def disable(): ...    unregister / destroy what enable() did -- as a plugin's XPluginDisable (optional): run
                          before the next apply replaces this code (once it compiles and runs), before Reset state,
                          and when the canvas closes. What lives outside `STATE` and the code -- flight loops,
                          command handlers, datarefs, fonts, textures ... -- needs it: else each apply adds another.

or the same written as methods of a plugin's class -- method-style:

    def enable(self): ...
    def draw(self, windowID, refCon): ...
    def disable(self): ...

where `self` is `STATE` (below): self.x is STATE.x. A draw() with exactly three positional parameters is
method-style; enable() / disable() are when they take one parameter. Each hook is either; STATE is a global too.
(setup() / teardown(), their names before, are refused, with a note.)

plus any helper functions and constants it likes. Every canvas gives it math, time, random, and:

    STATE                 an object kept across applies (STATE.default(x=0) sets x only if it is not set yet);
                          "Reset state" empties it (in capitals, as TITLE, WIDTH ...: a name the canvas gives).
                          STATE.refCon, if set, is draw()'s and drawAfter()'s refCon (else None)
    print(...), log(...)  write to the editor's output pane

and each adds its own (see ImguiCanvas.namespace(), PanelCanvas.namespace()).

Errors never stop the display window: a syntax error, or an exception while the module runs, keeps the last
good code running. An exception in draw() pauses it until the next apply (or Retry); what draw() leaves
unbalanced (a push without its pop ...) is recovered after every draw().

The editor's text is saved to autosave.py on each apply and when the plugin closes, and reloaded the next
time; File > Open... / Save... read and write other files there. The theme chosen in the settings, whether
the output pane is shown, whether the key table is pinned open, Hints, and the font size are remembered in
prefs.json there. "There" is each canvas's own folder in Output/preferences (Canvas.sketch_dir()).
"""
import builtins
import collections
import hashlib
import inspect
import json
import linecache
import math
import os
import random
import re
import time
import traceback
import types
import webbrowser
from typing import Any, Callable, Optional

from XPPython3 import xp
import imgee
from imgui_bundle import imgui
from imgee import timed_tooltip
from imgee.themes import THEME_NAMES, THEME_TIPS, SharedTheme
from . import code_assist

from . import clipboard, completion, highlight as hl, popup, tips

V2 = imgui.ImVec2
V4 = imgui.ImVec4
IT = imgui.InputTextFlags_

FONT_DIR = imgee.FONT_DIR   # (ImGee's Roboto set)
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
EXAMPLES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "examples")   # examples/<canvas>/*.py
OUTPUT_LINES = 500
PREVIOUS_SKETCHES = 5           # File > Previous sketches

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
# edit the text; ImGui's own Ctrl+A (select all) and Ctrl+Y (redo) give way to ^A and ^Y (paste, as ^V).

# The Signature hints checkbox's tooltip (in the settings popup): a canvas adds its own paragraph (HINTS_NAMES) about the names its code knows.
HINTS_HELP = (   # Markdown keeps line breaks: one line per paragraph (the tooltip wraps them)
    "**Signature hints**: When enabled, function parameters are shown, with the parameter "
    "you're typing highlighted, with the start of its docstring.")
# Other names a hook may have, so code written for a plugin or a device runs as is: the hook's own name first,
# then its aliases -- the first one the code defines (as a function) is used.
HOOK_NAMES = {"draw": ("draw", "screenDraw", "myDraw", "myScreenDraw", "bezelDraw", "myBezelDraw", "before", "after"),
              "drawAfter": ("drawAfter", "myDrawAfter")}
# Each name's parameters (method-style: one more, first -- self, which is STATE), as the X-Plane callback it is
# named for: a window's draw, an avionics device's screen or bezel, an avionics before / after callback.
HOOK_PARAMS = {**{n: ("windowID", "refCon") for n in ("draw", "myDraw", "drawAfter", "myDrawAfter")},
               **{n: ("refCon",) for n in ("screenDraw", "myScreenDraw")},
               **{n: ("r", "g", "b", "refCon") for n in ("bezelDraw", "myBezelDraw")},
               **{n: ("deviceID", "isBefore", "refCon") for n in ("before", "after")}}


def hook_args(name: str, windowID: Any, refCon: Any) -> tuple:
    """What a draw hook named `name` is called with (after STATE, method-style): no ambient tint for a bezel
    (1.0, 1.0, 1.0); the display window's ID as an avionics callback's deviceID, isBefore 1 for before(), 0 for
    after()."""
    params = HOOK_PARAMS.get(name, ("windowID", "refCon"))
    if params == ("refCon",):
        return (refCon,)
    if params == ("r", "g", "b", "refCon"):
        return (1.0, 1.0, 1.0, refCon)
    if params == ("deviceID", "isBefore", "refCon"):
        return (windowID, 1 if name == "before" else 0, refCon)
    return (windowID, refCon)
HOOKS = {"enable", "disable", "TITLE", "WIDTH", "HEIGHT", "TRANSLATE", "SCALE",
         *HOOK_NAMES["draw"], *HOOK_NAMES["drawAfter"]}   # highlighted


def find_hook(ns: dict, hook: str) -> tuple[str, Any]:
    """(the name, the function) of hook in the code's namespace -- its own name, else the first alias the code
    defines (HOOK_NAMES) -- or (hook, None)."""
    for name in HOOK_NAMES.get(hook, (hook,)):
        fn = ns.get(name)
        if callable(fn):
            return name, fn
    return hook, None

# The editor's keys: the ? button's table (hover; its menu pins it open). ^ is Ctrl.
KEY_COLUMNS = ("Moving", "Editing", "Code")
KEY_HELP = (
    ("<kbd>Ctrl+A</kbd> <kbd>Ctrl+E</kbd>: Start / End of line", "<kbd>Ctrl+K</kbd>: Cut to end of line", "<kbd>Ctrl+Enter</kbd>: Apply"),
    ("<kbd>Ctrl+F</kbd> <kbd>Ctrl+B</kbd>: Forward / Back a character", "<kbd>Ctrl+D</kbd>: Delete next character", "<kbd>Ctrl+O</kbd>: Open a line"),
    ("<kbd>Ctrl+N</kbd> <kbd>Ctrl+P</kbd> <kbd>↓</kbd> <kbd>↑</kbd>: Next / Prev line",
     "<kbd>Alt+D</kbd> <kbd>Alt+Backspace</kbd>: Kill next/prev word", "<kbd>Tab</kbd>: Complete / Indent"),
    ("<kbd>Alt+F</kbd> <kbd>Alt+B</kbd>: Forward / Back a word", "<kbd>Ctrl+_</kbd>: Undo", "<kbd>Shift+Tab</kbd>: Dedent"),
    ("<kbd>Ctrl+T</kbd>: Transpose", "<kbd>Ctrl+X</kbd> <kbd>Ctrl+C</kbd> <kbd>Ctrl+V</kbd>: Cut / Copy / Paste",
     "<kbd>Ctrl+G</kbd>: Cancel (selection, hint, list)"),
    ("<kbd>Ctrl+=</kbd> <kbd>Ctrl+-</kbd> <kbd>Ctrl+0</kbd>: Font size", "", ""))


class CodeEditor:
    TAB = 4

    def __init__(self) -> None:
        self.font: Any = None
        self.font_size = float(MONO_SIZE)
        self.line_numbers = True
        self.error_line: Optional[int] = None    # 1-based, marked in red
        self.kill_buffer = ""                    # the last cut (^K, Alt+D, Alt+Backspace): also on the clipboard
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
        self.completions = completion.CompletionList()   # Tab's list of candidates, while open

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
            if self.completions:
                self.completions.close()
            return
        if self.completions:                                        # the completion list has the keys
            nav = ((K.up_arrow, -1), (K.down_arrow, 1)) + (((K.p, -1), (K.n, 1)) if ctrl else ())
            for key, step in nav:
                if (key in (K.p, K.n) or not ctrl) and imgui.is_key_pressed(key):
                    imgui.internal.set_key_owner(key, owner, lock)
                    self.completions.move(step)
                    if key in (K.up_arrow, K.down_arrow):
                        # A multi-line InputText re-takes Up/Down (SetKeyOwner, unlocking them) every frame
                        # it is active, so the lock above doesn't hold: it moves the cursor a line, which
                        # would close the list. Put the cursor back, in the callback.
                        self.pending = "keep_cursor"
                    return
            if not ctrl and imgui.is_key_pressed(K.tab):
                imgui.internal.set_key_owner(K.tab, owner, lock)
                self.pending = "accept_completion"
                return
            if not ctrl and (imgui.is_key_pressed(K.enter) or imgui.is_key_pressed(K.keypad_enter)):
                # Enter, too, is the InputText's every frame (it would insert a newline first): it ignores
                # this frame's keys, and the choice goes in on the next frame (as Alt+Backspace).
                self.read_only_frame = True
                self.next_cmd = "accept_completion"
                return
            if ctrl and imgui.is_key_pressed(K.g):
                imgui.internal.set_key_owner(K.g, owner, lock)
                self.completions.close()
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
                             (K.t, "transpose_chars"), (K.g, "keyboard_quit"), (K.y, "paste")):
                if imgui.is_key_pressed(key):
                    imgui.internal.set_key_owner(key, owner, lock)     # (not ImGui's select all, redo)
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

        def kill(a: int, b: int) -> None:
            """Cut text[a:b] to the clipboard (each cut replaces what is there: consecutive cuts don't add up)."""
            self.kill_buffer = text[a:b]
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
            kill(a, i)
            i = a
        elif cmd == "open_line":
            insert(i, "\n")
        elif cmd == "paste":                         # ^Y: as ^V -- the clipboard, over the selection if any
            if d.has_selection():
                s0, s1 = sorted((d.selection_start, d.selection_end))
                a = len(text.encode("utf-8")[:s0].decode("utf-8", "ignore"))
                b = len(text.encode("utf-8")[:s1].decode("utf-8", "ignore"))
                delete(a, b)
                i = a
            s = (imgui.get_clipboard_text() or "").replace("\r\n", "\n").replace("\r", "\n")
            insert(i, s)
            i += len(s)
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
        elif cmd == "keep_cursor":                   # (Up/Down chose in the completion list)
            i = min(self.cursor, n)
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
            if self.completions and token:
                choice = self.completions.choice()
                delete(i - len(token), i)
                insert(i - len(token), choice)
                i += len(choice) - len(token)
            self.completions.close()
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
        self.completions.open(matches, self.line)
        return i

    def update_popup(self) -> None:
        """Keep the list to what still matches what is typed; close it when nothing does."""
        line_start = self.text.rfind("\n", 0, self.cursor) + 1
        token = code_assist.token_before(self.text[line_start:self.cursor])
        self.completions.update(token, self.text.count("\n", 0, self.cursor) + 1, self.active)

    def cursor_screen_pos(self, x0: float, y0: float, fs: float) -> tuple[float, float]:
        line_start = self.text.rfind("\n", 0, self.cursor) + 1
        return x0 + self.text_width(self.text[line_start:self.cursor]), y0 + (self.line - 1) * fs

    def draw_popup(self, x0: float, y0: float, fs: float) -> None:
        line_start = self.text.rfind("\n", 0, self.cursor) + 1
        token = code_assist.token_before(self.text[line_start:self.cursor])
        x = x0 + self.text_width(self.text[line_start:self.cursor - len(token)])
        self.completions.draw(x, y0 + self.line * fs, token)

    def draw_hint(self, x0: float, y0: float, fs: float, colors: dict[str, int], top: float) -> None:
        """The signature of the call being typed, its current parameter highlighted, above the cursor."""
        self.hint_visible = False
        if not (self.hints and self.active) or self.completions:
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
        if not popup.begin_tooltip():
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
        if self.completions:
            self.draw_popup(x0, y0, fs)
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


def draw_form(fn: Callable, name: str) -> Optional[str]:
    """How the draw hook `name` (draw, drawAfter or an alias: HOOK_PARAMS) is called: "plain", with its parameters;
    "self", method-style, with STATE first; None: neither. Only plain positional parameters, exactly that many (or
    one more, method-style) -- no *args, **kwargs, keyword-only ones. Names are free, but a first one named self
    makes it method-style: draw(self, b) is refused (draw(self, windowID, refCon))."""
    try:
        params = list(inspect.signature(fn).parameters.values())
    except ValueError:                           # (no signature to inspect: give it the benefit of the doubt)
        return "plain"
    positional = (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    if any(p.kind not in positional for p in params):
        return None
    n = len(HOOK_PARAMS.get(name, ("windowID", "refCon")))
    if len(params) == n + 1:
        return "self"
    if len(params) == n and not (params and params[0].name == "self"):
        return "plain"
    return None


def draw_forms(name: str) -> str:
    """The signatures the draw hook `name` may have, for an error message."""
    params = ", ".join(HOOK_PARAMS.get(name, ("windowID", "refCon")))
    return f"def {name}({params}): or, method-style, def {name}(self, {params}): (self is STATE)"


def hook_form(fn: Callable) -> Optional[str]:
    """How enable() / disable() is called: "plain", fn(); "self", method-style, fn(STATE); None: neither."""
    try:
        if can_call(fn, 0):
            return "plain"
        return "self" if can_call(fn, 1) else None
    except ValueError:
        return "plain"




def first_line(fn: Any) -> Optional[int]:
    """The line of fn's def (for the error line), if it has one."""
    return getattr(getattr(fn, "__code__", None), "co_firstlineno", None)


class State(types.SimpleNamespace):
    """The user code's `STATE`: kept across applies."""

    def default(self, **values: Any) -> None:
        """Set each value only if it is not set yet."""
        for k, v in values.items():
            if k not in self.__dict__:
                setattr(self, k, v)


NO_IMGUI_HERE = "ImGui can't draw here: this display is not an ImGui window (ImGui Canvas draws with ImGui)"


def _no_frame(name: str) -> Callable:
    def call(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError(f"{name}(): {NO_IMGUI_HERE}")
    call.__name__ = call.__qualname__ = name.rsplit(".", 1)[-1]
    return call


class NoImguiModule(types.ModuleType):
    """What a panel-graphics or OpenGL canvas's code gets for imgui_bundle (its imgui ...) and imgee:
    its classes, enums and constants (ImVec2, Col_ ...) as they are, but each function raising RuntimeError
    -- at the call, so the error names the line -- instead of crashing for want of an ImGui frame."""

    def __init__(self, real: types.ModuleType) -> None:
        super().__init__(real.__name__, real.__doc__)
        self.__dict__["_real"] = real
        self.__dict__["_short"] = real.__name__.replace("imgui_bundle._imgui_bundle.", "").replace("imgee._imgee", "imgee")

    def __getattr__(self, name: str) -> Any:
        value = getattr(self.__dict__["_real"], name)
        if isinstance(value, types.ModuleType):
            return NoImguiModule(value)
        if callable(value) and not isinstance(value, type):
            return _no_frame(f"{self.__dict__['_short']}.{name}")
        return value

    def __dir__(self) -> list[str]:
        return dir(self.__dict__["_real"])


def builtins_without_imgui() -> dict:
    """__builtins__ for a panel-graphics or OpenGL canvas's code: its imports of imgui_bundle and imgee (from
    imgui_bundle import imgui; import imgee; from imgee import markdown ...) give a NoImguiModule."""
    real_import = builtins.__import__

    def guarded_import(name: str, globals_: Any = None, locals_: Any = None, fromlist: Any = (), level: int = 0) -> Any:
        mod = real_import(name, globals_, locals_, fromlist, level)
        if level == 0 and name.split(".")[0] in ("imgui_bundle", "imgee"):
            return NoImguiModule(mod)
        return mod

    b = dict(builtins.__dict__)
    b["__import__"] = guarded_import
    return b


class ImguiSandbox:
    """Where a panel-graphics or OpenGL canvas's draw() runs: its own (hidden) ImGui context, with a frame in
    progress. Its display is not an ImGui window: without a frame, ImGui calls would crash (its widgets
    dereference the current window, which only a frame has) -- the whole sim. The code's own imports of ImGui
    raise at the call (NoImguiModule); this catches ImGui reached otherwise (e.g. through a module of the
    user's), harmlessly: .used says whether draw() drew anything with ImGui, and the canvas raises then.

        with self.imgui_sandbox:
            draw(...)
        if self.imgui_sandbox.used: ...
    """

    def __init__(self) -> None:
        self.ctx: Any = None
        self.previous: Any = None
        self.used = False

    def __enter__(self) -> "ImguiSandbox":
        self.previous = imgui.get_current_context()
        if self.ctx is None:
            self.ctx = imgui.create_context()
            imgui.set_current_context(self.ctx)
            io = imgui.get_io()
            io.set_ini_filename(None)                           # (no imgui.ini)
            io.backend_flags |= imgui.BackendFlags_.renderer_has_textures   # (its font texture: see __exit__)
            io.config_error_recovery_enable_assert = False      # what draw() leaves open: recovered, not raised
            io.config_error_recovery_enable_tooltip = False
        else:
            imgui.set_current_context(self.ctx)
        io = imgui.get_io()
        io.display_size = V2(800.0, 600.0)
        io.delta_time = 1.0 / 60.0
        imgui.new_frame()
        return self

    def __exit__(self, *exc: Any) -> None:
        try:
            imgui.render()
            self.used = imgui.get_draw_data().total_vtx_count > 0   # (the implicit window draws only if written to)
            S = imgui.ImTextureStatus
            for tex in imgui.get_platform_io().textures:             # no renderer: "created" / "destroyed" as asked
                if tex.status in (S.want_create, S.want_updates):
                    tex.status = S.ok
                elif tex.status == S.want_destroy:
                    tex.status = S.destroyed
        finally:
            if self.previous is not None:
                imgui.set_current_context(self.previous)
        # (returns None: draw()'s exception, if any, goes on)

    def destroy(self) -> None:
        if self.ctx is not None:
            previous = imgui.get_current_context()
            imgui.destroy_context(self.ctx)
            if previous is not None and previous is not self.ctx:
                imgui.set_current_context(previous)
            self.ctx = None


class Canvas:
    """A live-coding canvas: the editor window's draw (draw), the display window's draw (display_draw), and
    the code between them. The windows themselves are made by the plugin (or by standalone.py):
    open_display() is how the editor asks for the display window, and display_win is that window once open.

    A base class: a canvas (ImguiCanvas, PanelCanvas) sets the class attributes below, and provides
    namespace() -- what its code sees -- and display_draw(), which runs the code's draw()."""

    NAME = "Canvas"                  # menu item / window titles
    TAG = "[Canvas]"                 # log lines
    SLUG = "canvas"                  # the code's module name, and its file names in tracebacks (<canvas-N>)
    SKETCH_SUBDIR = "XPPython3_Canvas"   # sketches, autosave and prefs, in Output/preferences ...
    SKETCH_ENV = "CANVAS_DIR"        # ... or here, if set (test runs: not the sim's)
    AFTER_HOOK = ""                  # the code's optional hook run after draw() -- ImGui Canvas: "drawAfter"
    HELP_URL = HELP_URL              # the Help button's page
    EXAMPLES_SUBDIR = ""             # the Examples menu: the files in examples/<this>/ (see load_examples()) ...
    EXAMPLES: dict[str, str] = {"Empty": "def draw(windowID, refCon):\n    pass\n"}   # ... or, with none, this
    DEFAULT_EXAMPLE = "Hello"        # the text the first time (no autosave yet); else the first example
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
                "STATE": self.state, "print": self.print_, "log": self.print_}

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
        self.editor.names = {**{n: "injected" for n in self.INJECTED | {"math", "time", "random", "STATE", "log"}},
                             **{n: "hook" for n in HOOKS}}

        self.source = ""                         # the editor's text
        self.applied_source: Optional[str] = None
        self.good_source: Optional[str] = None   # the last applied code whose draw() completed (see revert())
        self.enable_failed = False               # the running code's enable() raised (see revert_to_good())
        self.aspect_last: Optional[tuple] = None  # the display's geometry as of keep_aspect()'s last look
        self.buffer_gen = 0                      # bumped when the text is replaced (example, file): a new widget id
        self.refocus = False
        self.dirty_at: Optional[float] = None    # when the text last changed, if not applied since
        self.auto_apply = True

        self.gen = 0                             # each compile gets its own file name, for tracebacks
        self.ns: Optional[dict] = None           # the running code's module namespace
        self.draw_fn: Optional[Callable] = None
        self.draw_self = False                   # draw() is method-style: draw(STATE, windowID, refCon)
        self.after_fn: Optional[Callable] = None # the code's AFTER_HOOK (drawAfter), if it has one
        self.after_self = False                  # ... method-style
        self.draw_name = "draw"                  # the names the code gave them (an alias: see HOOK_NAMES, hook_args())
        self.after_name = ""
        self.running_file: Optional[str] = None
        self.state = State()
        self.seed_state()
        self.applied_at: Optional[float] = None

        self.error: Optional[str] = None         # the status line's error (compile/exec/enable/draw)
        self.error_line: Optional[int] = None
        self.draw_error: Optional[str] = None    # draw() raised: paused until the next apply / Retry
        self.draw_error_status: tuple[Optional[str], Optional[int]] = (None, None)   # its status line, error line
        self.warning: Optional[str] = None       # draw() left a stack (push / pop ...) unbalanced
        self.output: collections.deque = collections.deque(maxlen=OUTPUT_LINES)
        self.output_scroll = False
        self.output_total = 0                    # lines printed, ever ...
        self.output_seen = 0                     # ... and how many of them while the pane was open
        self.show_output = True                  # the output strip expanded (remembered)
        self.show_keys = False                   # the key table pinned open (remembered)
        self.font_scale = 1.0                    # ^= ^- ^0 (remembered)
        self.zoom_note_at: Optional[float] = None   # when the font size last changed (a brief note shows it)
        self.footer_h: Optional[float] = None    # the key table + status bar's height, measured each frame

        self.open_dialog = False
        self.save_dialog = False
        self.current_file = ""
        self.pending_load: Optional[tuple[str, str]] = None   # load(): (text, why), for the next frame
        self.loaded: Optional[str] = None        # digest() of the text last loaded or saved: changed since? (remembered)

        self.load_prefs()
        self.examples = self.load_examples()
        self.source = self.load_autosave() or self.examples.get(self.DEFAULT_EXAMPLE) \
            or next(iter(self.examples.values()))
        self.apply()

    @classmethod
    def load_examples(cls) -> dict[str, str]:
        """The Examples menu: each file in examples/<EXAMPLES_SUBDIR>/, read when the canvas opens (a file added
        there is in the menu the next time). In the order of the files' leading numbers (then, unnumbered, by name),
        named by the file name without its number and with spaces for underscores: 10_Hello.py is "Hello",
        40_Transforms_&_scissor.py "Transforms & scissor". None there (or unreadable): EXAMPLES."""
        folder = os.path.join(EXAMPLES_DIR, cls.EXAMPLES_SUBDIR)
        examples: dict[str, str] = {}
        def order(filename: str) -> tuple[float, str]:      # by the leading number, then (none) by name
            m = re.match(r"(\d+)[_ -]", filename)
            return (int(m.group(1)) if m else float("inf"), filename.lower())

        try:
            names = sorted((n for n in os.listdir(folder) if n.endswith(".py") and not n.startswith(".")), key=order)
        except OSError:
            names = []
        for filename in names:
            name = re.sub(r"^\d+[_ -]", "", filename[:-3]).replace("_", " ")
            try:
                with open(os.path.join(folder, filename), encoding="utf-8", newline="") as f:
                    examples[name] = f.read()
            except (OSError, UnicodeDecodeError) as e:
                xp.log(f"{cls.TAG} example {filename} not read: {e}")
        return examples or dict(cls.EXAMPLES)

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
            self.loaded = prefs.get("loaded")
        except (OSError, ValueError, AttributeError):
            return
        if self.theme is not None and name in THEME_NAMES:
            self.theme.set(THEME_NAMES.index(name))

    def save_prefs(self) -> None:
        prefs: dict[str, Any] = {"keys": self.show_keys, "output": self.show_output, "hints": self.editor.hints,
                                 "fontScale": self.font_scale, "loaded": self.loaded}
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

    # The text replaced by an example or a file is kept, unless it is one itself, unchanged: the last few, as
    # previous_1.py (the newest) ... in the sketch folder, for File > Previous sketches.

    @staticmethod
    def digest(text: str) -> str:
        return hashlib.sha1(text.encode("utf-8")).hexdigest()

    def previous_paths(self) -> list[str]:
        return [os.path.join(self.sketch_dir(), f"previous_{n}.py") for n in range(1, PREVIOUS_SKETCHES + 1)]

    def previous_sketches(self) -> list[tuple[str, str]]:
        """[(a label: when it was replaced, and its TITLE, first comment or first statement, the text)], the newest
        first."""
        found = []
        for path in self.previous_paths():
            try:
                with open(path, encoding="utf-8") as f:
                    text = f.read()
                when = time.strftime("%b %d %H:%M", time.localtime(os.path.getmtime(path)))
            except (OSError, UnicodeDecodeError):
                continue
            title = re.search(r"^TITLE\s*=\s*[\"'](.+?)[\"']", text, re.M)
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            first = next((ln.lstrip("# ") for ln in lines if ln.startswith("#")), "") \
                or next((ln for ln in lines if not re.match(r"(def|import|from|pass)\b", ln)), "")
            found.append((f"{when}   {title.group(1) if title else first[:50]}", text))
        return found

    def keep_sketch(self) -> None:
        """Before the editor's text is replaced: keep it as previous_1.py, the others moving up by one."""
        text = self.source
        if not text.strip() or self.digest(text) == self.loaded or text in self.examples.values():
            return
        paths = self.previous_paths()
        free = len(paths) - 1                                # the place to fill: the oldest's, or ...
        for i, path in enumerate(paths):
            try:
                with open(path, encoding="utf-8") as f:
                    if f.read() == text:                     # ... this same text's
                        free = i
                        break
            except (OSError, UnicodeDecodeError):            # ... or an empty one
                free = i
                break
        try:
            for i in range(free, 0, -1):
                os.replace(paths[i - 1], paths[i])           # (keeps the time it was replaced)
        except OSError as e:
            self.print_(f"could not move the previous sketches: {e}")
        if self.write_file(paths[0], text):
            self.print_("your sketch is in File > Previous sketches")

    def load(self, text: str, name: str) -> None:
        """Replace the editor's text at the next frame -- for the code's owner, from outside this window's frame
        (I_PI_Devel.openInImguiCanvas())."""
        self.pending_load = (text, f"example: {name}")

    def replace_source(self, text: str, why: str) -> None:
        """New editor text from outside the widget (example, file): the widget gets a new id, since an active
        InputText keeps its own copy of the text."""
        self.keep_sketch()
        self.loaded = self.digest(text)
        self.save_prefs()
        self.current_file = ""
        self.source = text
        self.buffer_gen += 1
        self.print_(why)
        self.apply()

    # ---- output ---------------------------------------------------------------------

    def print_(self, *args: Any, sep: str = " ", end: str = "\n", **_kw: Any) -> None:
        text = sep.join(str(a) for a in args) + (end if end != "\n" else "")
        for line in text.split("\n"):
            self.output.append(line)
            self.output_total += 1
        self.output_scroll = True

    # ---- compile / apply ------------------------------------------------------------

    def assist_namespace(self) -> dict:
        """What hints and completion know: the code's own names (imgui, xp, STATE, ...), the running code's
        globals, self, which is STATE (but not in the code's own classes), and the names the editor's text
        defines (not yet applied: names only)."""
        ns = self.namespace()
        if self.ns:
            ns.update((k, v) for k, v in self.ns.items() if not k.startswith("__"))
        if not code_assist.in_class(self.editor.text, self.editor.cursor):
            ns.setdefault("self", self.state)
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
        draw_name, draw = find_hook(ns, "draw")
        if draw is None:
            drop()
            self.set_error("the code must define draw(windowID, refCon)")
            return False
        form = draw_form(draw, draw_name)
        if form is None:
            drop()
            self.set_error(f"{draw_name}() must be {draw_forms(draw_name)} -- these parameters, all required even if "
                           "unused, and no others", first_line(draw))
            return False
        for hook in ("enable", "disable"):
            fn = ns.get(hook)
            if callable(fn) and hook_form(fn) is None:
                drop()
                self.set_error(f"{hook}() must take no parameters, or, method-style, one: def {hook}(self): "
                               "(self is STATE)", first_line(fn))
                return False
        after_name, after = find_hook(ns, self.AFTER_HOOK) if self.AFTER_HOOK else ("", None)
        after_form = draw_form(after, after_name) if callable(after) else None
        if callable(after) and after_form is None:
            drop()
            self.set_error(f"{after_name}() must be {draw_forms(after_name)} -- these parameters, all required even "
                           "if unused, and no others", first_line(after))
            return False

        self.call_disable()                                  # the old code's last call
        if self.running_file:
            linecache.cache.pop(self.running_file, None)
        self.ns, self.draw_fn, self.running_file = ns, draw, filename
        self.draw_self = form == "self"
        self.draw_name = draw_name                           # (which alias: what it is called with, hook_args())
        self.after_fn = after if callable(after) else None
        self.after_self = after_form == "self"
        self.after_name = after_name
        self.editor.sig_cache.clear()                        # its definitions may have changed
        self.applied_source = self.source
        self.applied_at = time.time()
        self.error = self.error_line = self.draw_error = self.warning = None
        self.enable_failed = False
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
            if name == "enable":
                self.enable_failed = True

    def ref_con(self) -> Any:
        """The refCon draw() and drawAfter() are given: STATE.refCon if the code set one, else None -- as a
        plugin's window's refCon is whatever the plugin passed when creating it (the canvas's own, unused)."""
        return self.state.__dict__.get("refCon")

    def call_draw(self, windowID: Any, _refCon: Any) -> None:
        """The running code's draw(): draw(windowID, refCon), or, method-style, draw(STATE, windowID, refCon) --
        refCon from ref_con(); an alias with its own parameters (hook_args())."""
        assert self.draw_fn is not None
        args = hook_args(self.draw_name, windowID, self.ref_con())
        if self.draw_self:
            self.draw_fn(self.state, *args)
        else:
            self.draw_fn(*args)
        if self.after_fn is None and not self.enable_failed:  # (with drawAfter: when it completes too, below)
            self.good_source = self.applied_source           # (only reached if draw() didn't raise)

    def call_after(self, windowID: Any) -> None:
        """The running code's AFTER_HOOK (drawAfter), as draw(): (windowID, refCon), or (STATE, windowID, refCon)."""
        fn = self.after_fn
        assert fn is not None
        args = hook_args(self.after_name, windowID, self.ref_con())
        if self.after_self:
            fn(self.state, *args)  # pylint: disable=not-callable
        else:
            fn(*args)  # pylint: disable=not-callable
        if not self.enable_failed:
            self.good_source = self.applied_source           # (draw() and this both completed: see revert())

    def call_disable(self) -> None:
        self.call_hook("disable")

    def seed_state(self) -> None:
        """What `STATE` starts with -- when the canvas opens, and again after Reset state empties it: a
        canvas adds its own (e.g. a font and colors)."""

    def reset_state(self) -> None:
        """disable() -- undoing what enable() did --, empty `STATE`, and enable() again."""
        self.call_disable()
        self.state.__dict__.clear()
        self.seed_state()
        self.print_("STATE reset")
        self.draw_error = None
        self.enable_failed = False
        self.call_hook("enable")

    def title(self) -> str:
        t = self.ns.get("TITLE") if self.ns else None
        return str(t) if t else self.NAME

    def display_size_wanted(self) -> tuple[int, int]:
        """The code's WIDTH and HEIGHT (else DISPLAY_W, DISPLAY_H): the display window's size when it opens."""
        def size(name: str, default: int) -> int:
            try:
                v = int(self.ns.get(name, default)) if self.ns else default
            except (TypeError, ValueError):
                return default
            return v if v > 0 else default
        return size("WIDTH", DISPLAY_W), size("HEIGHT", DISPLAY_H)

    def keep_aspect(self, windowID: Any) -> None:
        """SCALE: hold the display window to WIDTH : HEIGHT as it is resized -- X-Plane's resizing limits have no
        aspect ratio, so the side the user did not drag is set to match (the larger change wins; top-left stays
        put). Not while popped out (an OS window), nor without SCALE."""
        if windowID is None or not (self.ns and self.ns.get("SCALE", False)):
            self.aspect_last = None
            return
        try:
            if xp.windowIsPoppedOut(windowID):
                return
            geometry = xp.getWindowGeometry(windowID)
        except Exception:  # pylint: disable=broad-except
            return
        if not geometry:
            return
        left, top, right, bottom = geometry
        w, h = right - left, top - bottom
        want_w, want_h = self.display_size_wanted()
        last, self.aspect_last = self.aspect_last, (left, top, right, bottom)
        if w <= 0 or h <= 0 or abs(h - w * want_h / want_w) < 1.0:     # (already in proportion, to a pixel)
            return
        last_w, last_h = (last[2] - last[0], last[1] - last[3]) if last else (w, h)
        if abs(w - last_w) >= abs(h - last_h):                          # the width changed (or SCALE just on)
            bottom = top - round(w * want_h / want_w)
        else:                                                           # the height changed: the width follows
            right = left + round(h * want_w / want_h)
        xp.setWindowGeometry(windowID, left, top, right, bottom)
        self.aspect_last = (left, top, right, bottom)

    def draw_transform(self, width: float, height: float) -> tuple[bool, Optional[tuple[float, float]]]:
        """(TRANSLATE, the scale for SCALE or None), for a window width x height: how a panel-graphics or OpenGL
        canvas transforms around draw()."""
        translate = bool(self.ns.get("TRANSLATE", True)) if self.ns else True
        if not (self.ns and self.ns.get("SCALE", False)):
            return translate, None
        w, h = self.display_size_wanted()
        return translate, (width / w, height / h)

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
        atlas, R = imgui.get_io().fonts, imgee.ImFontRole
        for role, name, size in ((R.bold, "Roboto-Bold.ttf", 16), (R.italic, "Roboto-Italic.ttf", 16),
                                 (R.bold_italic, "Roboto-BoldItalic.ttf", 16), (R.monospace, "RobotoMono-Regular.ttf", 15)):
            path = os.path.join(FONT_DIR, name)
            if os.path.exists(path):
                imgee.set_font_role(role, atlas.add_font_from_file_ttf(path, size))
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
        if imgui.is_key_pressed(K.equal) or imgui.is_key_pressed(K.keypad_add):
            self.zoom(1)
        elif (imgui.is_key_pressed(K.minus) and not io.key_shift) or imgui.is_key_pressed(K.keypad_subtract):
            self.zoom(-1)
        elif imgui.is_key_pressed(K._0, False):  # pylint: disable=protected-access
            self.zoom(0)

    def zoom(self, step: int) -> None:
        """Font size: +10% (1), -10% (-1) or back to 100% (0) -- ^= ^- ^0, or the settings popup."""
        scale = 1.0 if step == 0 else round(self.font_scale + 0.1 * step, 2)
        self.font_scale = min(max(scale, FONT_SCALES[0]), FONT_SCALES[1])
        self.zoom_note_at = time.perf_counter()
        self.save_prefs()

    def draw_contents(self) -> None:
        if self.pending_load is not None:
            (text, why), self.pending_load = self.pending_load, None
            self.replace_source(text, why)
        if self.zoom_note_at is not None and time.perf_counter() - self.zoom_note_at < 1.5:
            imgui.set_tooltip(f"Font size {round(self.font_scale * 100)}%")

        # editor; output strip (+ its pane, while expanded); key table (if pinned); status bar
        style = imgui.get_style()
        avail = imgui.get_content_region_avail()
        if self.footer_h is None:                            # first frame: estimate; afterwards, measured
            self.footer_h = imgui.get_frame_height_with_spacing()
        pane_h = 5 * imgui.get_text_line_height_with_spacing() + 2 * style.window_padding.y
        output_h = imgui.get_frame_height_with_spacing() + (pane_h + style.item_spacing.y if self.show_output else 0.0)
        editor_h = max(avail.y - output_h - self.footer_h - style.item_spacing.y, 80)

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

        self.output_strip(pane_h)
        y0 = imgui.get_cursor_pos_y()
        if self.show_keys:
            self.draw_key_table()
        self.status_bar()
        self.footer_h = imgui.get_cursor_pos_y() - y0
        self.file_dialogs()

    @staticmethod
    def button_w(label: str) -> float:
        return imgui.calc_text_size(label.split("##")[0]).x + 2 * imgui.get_style().frame_padding.x

    @staticmethod
    def icon_text_w(label: str) -> float:
        """An imgee.icon_button()'s width, with text: icon, gap, text, padding."""
        style = imgui.get_style()
        return (round(imgui.get_font_size() * 0.9) + style.item_inner_spacing.x
                + imgui.calc_text_size(label.split("##")[0]).x + 2 * style.frame_padding.x)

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
                    imgee.markdown.text(text)    # (Markdown: <kbd> keycaps; wrapped in narrow columns)
            imgui.end_table()

    # ---- the status bar: what is running at the left, the controls at the right -----

    STATUS_MIN_W = 160.0   # (x font scale) narrower than this, the controls go on a row of their own

    def status_bar(self) -> None:
        """One row: the status (clipped to fit) and, right-aligned, [Revert] [File] [gear] [?] [Apply][v].
        In a window too narrow for both, the controls get a row of their own under the status."""
        style = imgui.get_style()
        sp = style.item_spacing.x
        sq = imgui.get_frame_height()                         # the icon buttons are square
        to_good = self.revert_to_good()
        pending = self.auto_apply and self.dirty_at is not None   # (typing: no Revert flashing on and off)
        edited = to_good or (not pending and self.applied_source is not None and self.applied_source != self.source)
        widths = ([self.icon_text_w("Revert")] if edited else []) \
            + [self.icon_text_w("File"), sq, sq, self.button_w("Apply"), sq]
        total = sum(widths) + sp * (len(widths) - 2) + 1.0   # (Apply and its arrow abut, 1 px apart)
        left = imgui.get_cursor_pos_x()
        right = imgui.get_window_width() - style.window_padding.x            # (window coordinates)
        status_w = right - left - total - sp
        one_row = status_w >= self.STATUS_MIN_W * self.font_scale

        imgui.align_text_to_frame_padding()
        x0 = imgui.get_cursor_screen_pos()
        clip_right = x0.x + (status_w if one_row else right - left)
        imgui.push_clip_rect(V2(x0.x, x0.y), V2(clip_right, x0.y + imgui.get_frame_height()), True)
        self.status_text(clip_right)
        imgui.pop_clip_rect()

        if one_row:
            imgui.same_line()
        imgui.set_cursor_pos_x(max(left, right - total))
        if edited:
            if imgee.icon_button("Revert##revert", "undo"):
                self.revert()
            timed_tooltip.text_md("Back to the last code that drew without an error, and run it" if to_good
                            else "Back to the code that is running")
            imgui.same_line()
        self.file_button()
        imgui.same_line()
        self.settings_button()
        imgui.same_line()
        self.help_button()
        imgui.same_line()
        self.apply_button()

    def status_text(self, clip_right: float) -> None:
        """The status: running / error / nothing yet, edited since, the file, the cursor's line and column.
        Drawn in a clip rect ending at clip_right: what does not fit is cut off (the tooltips have it all)."""
        if self.error:
            first = self.error.split("\n", 1)[0]
            imgui.text_colored(RED, first)
            timed_tooltip.text(self.error, wrap=False)              # all of it: a traceback as is, not Markdown
            if self.ns is not None and self.draw_error is None:
                imgui.same_line()
                imgui.text_disabled("(the previous code is still running)")
        elif self.ns is not None:
            stamp = time.strftime("%H:%M:%S", time.localtime(self.applied_at or 0))
            imgui.text_colored(GREEN, f"Running {stamp}")
            timed_tooltip.text_md(f"Applied at {stamp}" + (" -- **auto-apply** is on" if self.auto_apply else ""))
            if self.warning:
                imgui.same_line()
                imgui.text_colored(AMBER, f"· unbalanced {self.UNBALANCED}, recovered")
                timed_tooltip.text(self.warning, wrap=False)
            if self.applied_source != self.source:
                imgui.same_line()
                imgui.text_colored(AMBER, "· edited" + (" (auto-apply pending)" if self.auto_apply and self.dirty_at else ""))
        else:
            imgui.text_disabled("Nothing applied yet")
        if self.current_file:
            imgui.same_line()
            imgui.text_disabled(f"· {os.path.basename(self.current_file)}")
            timed_tooltip.text(self.current_file, wrap=False)
        if self.editor.active:
            where = f"Ln {self.editor.line}, Col {self.editor.col}"
            w = imgui.calc_text_size(where).x
            imgui.same_line()
            x = imgui.get_cursor_screen_pos().x
            if x + w < clip_right:                            # at the status's right end, if there is room
                imgui.set_cursor_screen_pos(V2(clip_right - w, imgui.get_cursor_screen_pos().y))
            imgui.text_disabled(where)

    def file_button(self) -> None:
        """File [v]: Open... / Save... / Examples >."""
        if imgee.icon_button("File##file_btn", "caret-up", icon_on_right=True):
            imgee.open_popup_at_item("##file", imgee.PopupAnchor.above_item, imgee.PopupAlign.left)   # (the bar is at the bottom)
        timed_tooltip.text_md(f"Open or save a sketch (in `{self.sketch_dir()}`), or start from an example")
        if imgee.begin_anchored_popup("##file"):
            if imgui.menu_item_simple("Open..."):
                self.open_dialog = True
            if imgui.menu_item_simple("Save..."):
                self.save_dialog = True
            imgui.separator()
            examples_open = imgui.begin_menu("Examples")
            timed_tooltip.text_md(f"The files in `{os.path.join(EXAMPLES_DIR, self.EXAMPLES_SUBDIR)}`: add one (e.g. "
                            "`80_My_example.py`, named *My example*, after the others) and it is here the next "
                            "time this canvas opens")
            if examples_open:
                for name, src in self.examples.items():
                    if imgui.menu_item_simple(name):
                        self.replace_source(src, f"example: {name}")
                imgui.end_menu()
            previous_open = imgui.begin_menu("Previous sketches", os.path.exists(self.previous_paths()[0]))
            timed_tooltip.text_md("Your last sketches which an example or a file replaced")
            if previous_open:
                for i, (label, src) in enumerate(self.previous_sketches()):
                    if imgui.menu_item_simple(f"{label}##previous{i}"):
                        self.replace_source(src, "previous sketch")
                imgui.end_menu()
            imgui.end_popup()

    def settings_button(self) -> None:
        """The gear: Hints, theme, output pane, font size -- set once, so out of the way."""
        if imgee.icon_button("##settings_btn", "gear"):
            imgee.open_popup_at_item("##settings", imgee.PopupAnchor.above_item, imgee.PopupAlign.auto)
        if not imgui.is_popup_open("##settings"):
            timed_tooltip.text_md("Settings: hints, theme, font size")
        if imgee.begin_anchored_popup("##settings"):
            changed, self.editor.hints = imgui.checkbox("Signature hints", self.editor.hints)
            if changed:
                self.save_prefs()
            tips.long_md(HINTS_HELP + ("\n\n" + self.HINTS_NAMES if self.HINTS_NAMES else ""))

            changed, self.show_output = imgui.checkbox("Output pane", self.show_output)
            if changed:
                self.save_prefs()
            timed_tooltip.text_md("Also: click the **Output** strip above the status bar")

            if self.theme is not None:
                imgui.align_text_to_frame_padding()
                imgui.text("Theme")
                imgui.same_line()
                changed, idx = imgee.select_pulldown("##theme", self.theme.index, THEME_NAMES, THEME_TIPS,
                                                       150.0 * self.font_scale, anchor=imgee.PopupAnchor.above_item)
                if changed:
                    self.theme.set(idx)
                    self.save_prefs()

            imgui.align_text_to_frame_padding()
            imgui.text("Font size")
            imgui.same_line()
            if imgui.button("-##font_smaller"):
                self.zoom(-1)
            imgui.same_line()
            if imgui.button(f"{round(self.font_scale * 100)}%##font_reset"):
                self.zoom(0)
            timed_tooltip.text_md("Back to 100% (<kbd>Ctrl+0</kbd>)")
            imgui.same_line()
            if imgui.button("+##font_larger"):
                self.zoom(1)
            timed_tooltip.text_md("<kbd>Ctrl+=</kbd> / <kbd>Ctrl+-</kbd> in the editor")
            imgui.end_popup()

    def help_button(self) -> None:
        """?: hover for the key table; click for Pin key table / Documentation."""
        sq = imgui.get_frame_height()
        if imgui.button("?##help_btn", V2(sq, sq)):
            imgee.open_popup_at_item("##help", imgee.PopupAnchor.above_item, imgee.PopupAlign.auto)
        popup_open = imgui.is_popup_open("##help")
        if not popup_open and not self.show_keys and imgui.is_item_hovered():
            width = imgui.get_window_width() - 2 * imgui.get_style().window_padding.x   # as wide as pinned
            imgui.begin_tooltip()
            self.draw_key_table(width)
            imgui.text_disabled("Click ? to pin this table, or for the documentation.")
            imgui.end_tooltip()
        if imgee.begin_anchored_popup("##help"):
            clicked, _ = imgui.menu_item("Pin key table", "", self.show_keys)
            if clicked:
                self.show_keys = not self.show_keys
                self.save_prefs()
            if imgui.menu_item_simple("Documentation"):
                webbrowser.open(self.HELP_URL)
            timed_tooltip.text_md("XPPython3 documentation (opens in your browser)")
            imgui.end_popup()

    def apply_button(self) -> None:
        """[Apply][^]: a split button. Apply runs the code; the arrow has Auto-apply and Reset state. The arrow
        is green while auto-apply is on."""
        if imgui.button("Apply"):
            self.apply()
            self.show_display()
        timed_tooltip.text_md("Run the editor's code in the display window (<kbd>Ctrl+Enter</kbd> in the editor); "
                        "brings the display window to the front, reopening it if it was closed")
        imgui.same_line(0.0, 1.0)
        if imgee.icon_button("##apply_more", "caret-up", icon_color=GREEN if self.auto_apply else None):
            imgee.open_popup_at_item("##apply_menu", imgee.PopupAnchor.above_item, imgee.PopupAlign.right)
        if not imgui.is_popup_open("##apply_menu"):
            timed_tooltip.text_md("Auto-apply is **on**" if self.auto_apply else "Auto-apply is off")
        if imgee.begin_anchored_popup("##apply_menu"):
            clicked, _ = imgui.menu_item("Auto-apply", "", self.auto_apply)
            if clicked:
                self.auto_apply = not self.auto_apply
            timed_tooltip.text_md(f"Apply **{AUTO_APPLY_DELAY:.1f} s** after you stop typing")
            imgui.separator()
            if imgui.menu_item_simple("Reset state"):
                self.reset_state()
            timed_tooltip.text_md("Run `disable()`, empty `STATE`, and run `enable()` again")
            imgui.end_popup()

    # ---- the output strip and pane --------------------------------------------------

    def output_strip(self, pane_h: float) -> None:
        """Always shown: a strip -- [>] Output (N new) ........ [Clear] -- that expands to the pane.
        Collapsed, it counts the lines printed since it was last open."""
        style = imgui.get_style()
        if self.show_output:
            self.output_seen = self.output_total
        new = self.output_total - self.output_seen
        label = "Output" + (f"  ({new} new)" if new and not self.show_output else "")
        imgui.push_style_color(imgui.Col_.button, V4(0, 0, 0, 0))   # (a flat strip, not a button)
        if imgee.icon_button(f"{label}###output_strip", "caret-down" if self.show_output else "caret-right"):
            self.show_output = not self.show_output
            self.save_prefs()
        imgui.pop_style_color()
        timed_tooltip.text_md("Show / hide the output pane: `print()`, `log()` and errors")
        if self.show_output:
            imgui.same_line(max(imgui.get_cursor_pos_x(), imgui.get_window_width() - style.window_padding.x
                                - self.button_w("Clear")))
            if imgui.button("Clear##output_clear"):
                self.output.clear()
            if imgui.begin_child("##output", V2(-1, pane_h), imgui.ChildFlags_.borders):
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
            self.open_dialog, path = imgee.open_file_dialog("Open Canvas file", True, start, ".py")
            if path:
                try:
                    with open(path, encoding="utf-8") as f:
                        text = f.read()
                    self.replace_source(text, f"opened {path}")
                    self.current_file = path
                except OSError as e:
                    self.print_(f"could not read {path}: {e}")
        if self.save_dialog:
            name = os.path.basename(self.current_file) if self.current_file else "sketch.py"
            self.save_dialog, path = imgee.save_file_dialog("Save Canvas file", True, start, name, ".py")
            if path and self.write_file(path, self.source):
                self.current_file = path
                self.loaded = self.digest(self.source)
                self.save_prefs()
                self.print_(f"saved {path}")

    # ---- the end --------------------------------------------------------------------

    def revert_to_good(self) -> bool:
        """Does Revert go back to earlier code? Yes when the running code's draw() raised (it is paused), or
        its enable() did, and some earlier code drew without an error -- as after an auto-apply of an edit that
        runs but whose draw() or enable() fails: it was applied, so "the running code" is the broken one."""
        return ((self.draw_error is not None or self.enable_failed) and self.good_source is not None
                and self.good_source != self.applied_source)

    def revert(self) -> None:
        """Back to the code that is running. An error from the edited code (it failed to compile, run, or set
        up, so it never replaced the running code) goes with the edit; one from the running code itself (its
        draw() raised: paused) stays -- unless earlier code drew without an error (see revert_to_good()):
        then back to that code, applied again."""
        if self.revert_to_good():
            assert self.good_source is not None
            self.source = self.good_source
            self.buffer_gen += 1
            if self.apply():
                self.print_("reverted to the last code that drew without an error")
            return
        self.source = self.applied_source or ""
        self.buffer_gen += 1
        self.dirty_at = None
        if self.draw_error is None:
            self.error = self.error_line = None
        else:
            self.error, self.error_line = self.draw_error_status    # the running code's own error, again
        self.print_("reverted to the running code")

    def show_display(self) -> None:
        """An explicit Apply: reopen the display window if it has been closed, else bring it to the front (it
        may be behind the editor) -- without taking the keyboard from the editor. (Auto-apply does neither.)
        The owner's open_display() does both."""
        if self.open_display is not None:
            self.open_display()

    def display_closed(self) -> None:
        self.display_win = None

    def cleanup(self) -> None:
        self.autosave()
        self.call_disable()
