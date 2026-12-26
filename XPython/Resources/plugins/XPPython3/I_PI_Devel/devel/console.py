"""
Console -- a Python interpreter running inside X-Plane, in an xp_imgui window (part of I_PI_Devel):
test code, and run commands to get or change the sim's current state.

Same features as PI_MiniPython.py (which is built from XP Widgets), drawn with XPPython3's own
ImGui (imgui_bundle.imgui) in an xp_imgui.Window:

  * a scrolling output pane and a single-line input with ">>> " / "... " prompt,
    multi-line blocks (def / for / if ...) handled with codeop, like the real REPL
  * command history (Up/Down or ^P/^N), saved on stop and restored on start
  * editing keys (as Canvas's): ^A ^E ^F ^B ^D ^K ^T, Alt+F Alt+B (words), Alt+D Alt+Backspace (kill
    a word), ^G cancels (selection, hint, search), ^_ undoes; killed text is copied, ready to paste.
    ^L clears the output
  * <Tab> completes names / attributes (like the python REPL), or indents at the start of a line;
    Shift+Tab dedents the line (as in Canvas)
  * your code runs in its own namespace (xp, sys, os, re, math, time pre-imported)
  * in-line signature hints while typing a call: parameters (current one highlighted) and the
    start of the docstring; xp.* signatures come from xp.pyi
    (^G hides it until the next call, e.g. to see the output behind it; Signature hints, under the
    gear, turns them off, as in Canvas (remembered)
  * ? button: hover for a table of keys; click to pin it open (remembered) or for the documentation
  * ^S searches history (type to filter; ^S / Up older, Down newer; Enter puts it on the line)
  * ^= ^- ^0 change the font size (remembered)
  * ^M (or the Line | Editor switch) switches to a multi-line editor: Enter adds a line, Ctrl+Enter
    (or Run) runs it all; the value of a final expression is shown. Contents are kept.
    ^A ^E ^K work on the current line, ^N ^P (and the arrows) move between lines.
    ^L clears the editor; ^L again (editor empty) clears the output.
  * help(...) output is shown in the output pane

Code runs on X-Plane's main thread (it must: the SDK is not thread-safe), so a long-running
command freezes the sim until it completes.
  * ^V (or ^Y) pastes (multi-line) code from the system clipboard (which ^C, ^X, cuts and Canvas share), '>>> ' /
    '... ' prefixes stripped
  * ^R reloads scripts, ^Q quits X-Plane
  * /<regex> searches the xp module, ?<regex> searches datarefs, :<regex> searches commands
  * Python is highlighted (as in Canvas): the input line, the editor, and the code in the output
  * select output as in Canvas's editor -- drag, double-click (a word), triple-click (a line),
    Shift-click extends -- and ^C copies it (prompts included); pasting such a transcript back
    keeps only the code lines and strips the prompts. Option/Alt-drag selects for copying just the
    code (no prompts or output), for pasting into an editor
  * The gear: Signature hints, the theme -- ImGee's and Dear ImGui's, the same choices as Canvas, chosen
    independently of it -- and the font size (all remembered)
  * Do button; pop the window out with X-Plane's own title-bar button. Closed (its close
    box, the menu item or command, or exit()), it reopens docked -- never popped out

The window, its toggle command (XPPython3/devel/console) and its menu item
(XPPython3 > Devel > Console) are made by I_PI_Devel.py -- or, without X-Plane,
by tools/standalone.py console. Console is only the window's contents.
"""
import ast
import builtins
import codeop
import contextlib
import functools
import io
import json
import linecache
import math
import os
import queue
import re
import sys
import time
import traceback
import webbrowser
from typing import Any, Callable, Dict, List, Optional, Self, Tuple

from XPPython3 import xp
import imgee
from imgui_bundle import imgui
from imgee import themes, timed_tooltip
from XPPython3.utils import paste
from .code_assist import Signature, call_context, current_param, signature as find_signature, token_before
from . import code_assist
from XPPython3.utils import xp_web_api

from . import clipboard, completion, highlight as hl, popup, tips

Max_History = 500  # history kept (and saved) -- consecutive duplicates are dropped
Show_History = 20  # of which, this many are listed in the output pane on startup
History_Filename = 'console_history.txt'
Prefs_Filename = 'console_prefs.json'              # remembers e.g. whether the key table is shown
Max_Output_Lines = 5000
TAG = '[Console]'
HELP_URL = 'https://xppython3.rtfd.io/en/latest/development/index.html'

FONT_SIZE = 14             # the window's font (monospace: output, input, editor)
UI_FONT_SIZE = 16          # the buttons' font (as Canvas's)
UI_FONT = os.path.join(imgee.FONT_DIR, 'Roboto-Regular.ttf')
THEME_W = 150              # the theme selector's width (as Canvas's)
WIDTH, HEIGHT = 825, 420   # initial window size
MIN_W, MIN_H = 460, 220

PROMPT = '>>> '
CONTINUE = '... '


def rgba(r: float, g: float, b: float, a: float = 1.0) -> imgui.ImVec4:
    return imgui.ImVec4(r, g, b, a)


# The window's theme is one of themes.THEME_NAMES (the Theme selector -- the same choices as Canvas;
# remembered, by name, in Prefs_Filename). On top of it, colors for the output pane and hints: one set
# for dark themes, one for light, picked by the theme's window background (see updateColors()). Keys:
#   output line kinds 'cmd' 'out' 'err' 'info' 'echo' (None: the style's text color), and
#   'hint': the current parameter in a signature hint (also search highlights).
# 'echo' is input echoed for a Tab listing: never copied.
# updateColors() adds 'bg' / 'text', the output pane's background and default text: from the theme, but
# opaque and further apart than the window's own, so output reads clearly over the sim.
OUTPUT_COLORS: Dict[str, Dict[str, Optional[imgui.ImVec4]]] = {
    'dark': {
        'cmd': rgba(0.55, 0.80, 1.00),
        'out': None,
        'err': rgba(1.00, 0.45, 0.40),
        'info': rgba(0.72, 0.72, 0.72),
        'echo': rgba(0.55, 0.80, 1.00, 0.6),
        'hint': rgba(1.00, 0.85, 0.30),
    },
    'light': {
        'cmd': rgba(0.05, 0.30, 0.70),
        'out': None,
        'err': rgba(0.75, 0.10, 0.08),
        'info': rgba(0.38, 0.38, 0.38),
        'echo': rgba(0.05, 0.30, 0.70, 0.6),
        'hint': rgba(0.65, 0.38, 0.00),
    },
}
DEFAULT_THEME = 0          # index into themes.THEME_NAMES: Charcoal, as Canvas

# The current colors: updated in place each frame by updateColors(), so drawing code just reads it.
COLORS: Dict[str, Optional[imgui.ImVec4]] = dict(OUTPUT_COLORS['dark'], bg=rgba(0.02, 0.02, 0.03),
                                                 text=rgba(0.96, 0.96, 0.96))


def updateColors() -> None:
    """COLORS for the theme the window has just applied."""
    style = imgui.get_style()
    wb = style.color_(imgui.Col_.window_bg)
    tx = style.color_(imgui.Col_.text)
    light = (0.299 * wb.x + 0.587 * wb.y + 0.114 * wb.z) > 0.5
    COLORS.clear()
    COLORS.update(OUTPUT_COLORS['light' if light else 'dark'])
    if light:   # the background, toward white / black
        COLORS['bg'] = rgba(wb.x + (1 - wb.x) * 0.7, wb.y + (1 - wb.y) * 0.7, wb.z + (1 - wb.z) * 0.7)
    else:
        COLORS['bg'] = rgba(wb.x * 0.45, wb.y * 0.45, wb.z * 0.45)
    COLORS['text'] = rgba(tx.x, tx.y, tx.z)


ALT_NAME = 'Option' if sys.platform == 'darwin' else 'Alt'

# Key table: shown on hover over the ? button, or pinned above the footer from its menu.
KEY_COLUMNS = ('Moving', 'Editing', 'Code')
KEY_HELP = (
    ("<kbd>Ctrl+A</kbd> <kbd>Ctrl+E</kbd>: Start / End of line", "<kbd>Ctrl+K</kbd>: Cut to end of line", "<kbd>Ctrl+M</kbd>: Multi-line editor"),
    ("<kbd>Ctrl+F</kbd> <kbd>Ctrl+B</kbd>: Forward / Back char", "<kbd>Ctrl+D</kbd>: Delete next char",
     "<kbd>Return</kbd>: Run (<kbd>Ctrl+Enter</kbd>: editor)"),
    ("<kbd>Ctrl+P</kbd> <kbd>Ctrl+N</kbd> <kbd>↑</kbd> <kbd>↓</kbd>: History",
     "<kbd>Alt+D</kbd> <kbd>Alt+Delete</kbd>: Kill next / prev word", "<kbd>Tab</kbd>: Complete / Indent"),
    ("<kbd>Alt+F</kbd> <kbd>Alt+B</kbd>: Forward / Back word", "<kbd>Ctrl+_</kbd>: Undo", "<kbd>Shift+Tab</kbd>: Dedent"),
    ("<kbd>Ctrl+T</kbd>: Transpose", "<kbd>Ctrl+X</kbd> <kbd>Ctrl+C</kbd> <kbd>Ctrl+V</kbd>: Cut / Copy / Paste",
     "<kbd>Ctrl+G</kbd>: Cancel (selection, hint, search)"),
    ("<kbd>Ctrl+=</kbd> <kbd>Ctrl+-</kbd> <kbd>Ctrl+0</kbd>: Font size", "<kbd>Ctrl+L</kbd>: Clear (editor, output)",
     "/<SDK>, ?<dataref> :<command> : Search"),
    ("", "", "<kbd>Ctrl+S</kbd>: Search history")
)

# The Signature hints checkbox's tooltip, under the gear (as Canvas's HINTS_HELP)
HINTS_HELP = (   # Markdown keeps line breaks: one line per paragraph (the tooltip wraps them)
    "**Signature hints**: When enabled, function parameters are shown, with the parameter "
    "you're typing highlighted, with the start of its docstring.")


FONT_SCALES = (0.6, 2.5)   # font zoom limits (^= ^- ^0), 10% steps
SEARCH_ROWS = 8            # history-search matches shown at once
EDITOR_ROWS = (3, 15)      # multi-line editor height, in lines (it grows with its content)

# Ctrl+<key> / Alt+<key> -> action applied inside the input-text callback
CTRL_ACTIONS = ((imgui.Key.a, 'home'), (imgui.Key.e, 'end'),
                (imgui.Key.f, 'forward'), (imgui.Key.b, 'back'),
                (imgui.Key.d, 'delete'), (imgui.Key.k, 'kill'),
                (imgui.Key.n, 'next'), (imgui.Key.p, 'prev'),
                (imgui.Key.t, 'transpose'), (imgui.Key.g, 'cancel'))
ALT_ACTIONS = ((imgui.Key.f, 'wordForward'), (imgui.Key.b, 'wordBack'),
               (imgui.Key.d, 'killWord'), (imgui.Key.backspace, 'killWordBack'))


def word_end(s: str, i: int) -> int:
    while i < len(s) and not (s[i].isalnum() or s[i] == '_'):
        i += 1
    while i < len(s) and (s[i].isalnum() or s[i] == '_'):
        i += 1
    return i


def word_start(s: str, i: int) -> int:
    while i > 0 and not (s[i - 1].isalnum() or s[i - 1] == '_'):
        i -= 1
    while i > 0 and (s[i - 1].isalnum() or s[i - 1] == '_'):
        i -= 1
    return i


def font_path() -> Optional[str]:
    for name in ('DejaVuSansMono.ttf', 'DejaVuSans.ttf'):
        path = os.path.join(xp.getSystemPath(), 'Resources', 'fonts', name)
        if os.path.exists(path):
            return path
    return None


# Highlighting: the names your code is given are colored as Canvas colors the names it gives its code.
NAMES = {n: 'injected' for n in ('xp', 'sys', 'os', 're', 'math', 'time')}


@functools.lru_cache(maxsize=8192)
def code_spans(code: str) -> Tuple[Tuple[int, int, str], ...]:
    """Highlight spans for one line of code (cached: output lines are drawn every frame)."""
    return tuple(hl.highlight(code, NAMES)[0])


@functools.lru_cache(maxsize=16)
def block_spans(code: str) -> List[hl.Spans]:
    """Highlight spans for the editor's text, per line."""
    return hl.highlight(code, NAMES)


def load_ui_font() -> Any:
    """The buttons' font: Roboto (as Canvas's), with DejaVu Sans merged in for the symbols Roboto lacks
    (arrows: the key table's ↑ ↓). None if Roboto is missing (the window's font is used).
    Also the fonts for Markdown (the tooltips), as Canvas's: without these font roles -- which are per
    window -- bold, italic and `code` show in the body font."""
    if not os.path.exists(UI_FONT):
        return None
    fonts = imgui.get_io().fonts
    font = fonts.add_font_from_file_ttf(UI_FONT, UI_FONT_SIZE)
    fallback = os.path.join(xp.getSystemPath(), 'Resources', 'fonts', 'DejaVuSans.ttf')
    if os.path.exists(fallback):
        cfg = imgui.ImFontConfig()
        cfg.merge_mode = True
        fonts.add_font_from_file_ttf(fallback, UI_FONT_SIZE, cfg)
    R = imgee.ImFontRole
    imgee.set_font_role(R.regular, font)   # (Markdown's body text: Roboto, as Canvas's -- not the window's mono)
    for role, name, size in ((R.bold, 'Roboto-Bold.ttf', UI_FONT_SIZE), (R.italic, 'Roboto-Italic.ttf', UI_FONT_SIZE),
                             (R.bold_italic, 'Roboto-BoldItalic.ttf', UI_FONT_SIZE),
                             (R.monospace, 'RobotoMono-Regular.ttf', UI_FONT_SIZE - 1)):
        path = os.path.join(os.path.dirname(UI_FONT), name)
        if os.path.exists(path):
            imgee.set_font_role(role, fonts.add_font_from_file_ttf(path, size))
    return font


def make_namespace() -> dict:
    # Your code runs here, not in this plugin's module globals, so assigning e.g. `paste = 3`
    # or `imgui = None` can't break the interpreter itself.
    return {'__name__': '__console__', '__doc__': None, '__builtins__': builtins,
            'xp': xp, 'sys': sys, 'os': os, 're': re, 'math': math, 'time': time}


def history_path(name: str) -> str:
    """History and preferences live in X-Plane's preferences folder. $CONSOLE_DIR overrides it
    (e.g. for standalone.py test runs, so they don't overwrite the sim's history)."""
    return os.path.join(os.environ.get('CONSOLE_DIR') or os.path.dirname(xp.getPrefsPath()), name)


# Byte-offset helpers: imgui's callback cursor / selection positions are UTF-8 byte offsets.
def next_boundary(b: bytes, i: int) -> int:
    i = min(len(b), i + 1)
    while i < len(b) and (b[i] & 0xC0) == 0x80:
        i += 1
    return i


def prev_boundary(b: bytes, i: int) -> int:
    i = max(0, i - 1)
    while i > 0 and (b[i] & 0xC0) == 0x80:
        i -= 1
    return i


class Console:
    """The Console window's contents: draw(windowID, refCon) is the window's draw callback.
    The window itself is made by the plugin (I_PI_Devel.py) or by standalone.py, which set .win.
    request(action) asks the owner to run 'reload', 'quit' or 'close' outside the ImGui frame
    (see I_PI_Devel.py); without one (standalone.py), those actions do nothing."""

    def __init__(self: Self, request: Optional[Callable[[str], None]] = None) -> None:
        self.win: Any = None                   # the xp_imgui.Window (or standalone.py's window)
        self.request = request

        # interpreter state
        self.prompt = PROMPT
        self.partialCommand: List[str] = []
        self.prevCommands: List[str] = []
        self.historyIdx = 0
        self.historyDraft = ''
        self.namespace = make_namespace()
        self.completions = completion.CompletionList()   # Tab's list of candidates, while open
        self.completionEnter = False   # this frame's Enter accepted a completion (don't run the line)
        self.sigCache: Dict[str, Optional[Signature]] = {}   # cleared on each execute
        self.showKeys = False     # key table pinned open (remembered in Prefs_Filename)
        self.fontScale = 1.0      # ^= ^- ^0 (remembered)
        # The theme: an index into themes.THEME_NAMES (remembered, by name). The window applies it before
        # each frame it changes. self.theme.index is the one source of truth (see themeIdx).
        self.theme = themes.SharedTheme(DEFAULT_THEME)
        self.uiFont: Any = None                    # the buttons' font, loaded on the first frame
        self.editorMode = False   # ^T: multi-line editor instead of the input line (remembered)
        self.editorText = ''      # editor contents (kept after running, and across sessions)
        self.edCursor = 0         # editor cursor (bytes)
        self.edTabPressed = False
        self.edGoalCol: Optional[int] = None   # ^N / ^P column, kept across short lines ...
        self.edVertCursor = -1                 # ... while the cursor is where ^N / ^P left it
        self.edCursorToEnd = False  # put the cursor at the end when the editor (re)gains focus
        self.pendingEditorClear = False        # ^L in the editor
        self.pendingInsert: Optional[str] = None   # text for the editor callback to insert (^V)
        self.runCount = 0         # names '<editor-N>' sources, so tracebacks can show them
        self.searching = False    # ^S history search: the input holds the query
        self.searchSaved = ''     # input before ^S, restored on ^G / Esc
        self.searchQuery = ''
        self.searchSel = 0        # index into the matches, 0 = newest
        self.hints = True         # Signature hints (the gear): while typing a call (remembered)
        self.hintHidden = False   # ^G hides the hint; it reappears for the next call
        self.killed = ''          # the last cut (^K, Alt+D, Alt+Backspace), also on the clipboard
        self.nextAction: Optional[str] = None   # an action for the next frame (see readOnlyFrame)
        self.readOnlyFrame = False  # this frame, the field ignores keys (we act on them next frame)
        self.hintName = ''        # call the hint was last for
        self.settingsWasOpen = False   # the gear's popup was open last frame (closing it: back to the input)

        # output pane
        self.output: List[Tuple[str, str]] = []  # (kind, text)
        self.asyncQueue: queue.Queue = queue.Queue()  # filled by xp_web_api.getCommands (another thread)
        self.scrollToBottom = True
        self.footerH: Optional[float] = None
        # output-pane selection, as (line, column): where it began (the anchor) and where it is now
        self.outAnchor: Optional[Tuple[int, int]] = None
        self.outEnd: Optional[Tuple[int, int]] = None
        self.dragging = False
        self.dragCodeOnly = False              # this selection began with Alt/Option held: copy just the code
        # The last transcript copied, when its first line began part-way into a prompt line (so lost its
        # prompt): (the text copied, that first line with its prompt back). See pastedLines().
        self.lastCopy: Optional[Tuple[str, str]] = None
        self.outMaxLen = 0                     # longest output line, in characters (the pane's width)
        self.outLineX: Optional[float] = None  # screen x where output lines start (the input line aligns to it)
        self.edHasSel = False                  # the editor has a selection (^C copies that, not the output's)
        self.copyNote: Optional[Tuple[float, str]] = None  # (imgui time, message) shown briefly

        # input line
        self.inputText = ''
        self.pendingSet: Optional[Tuple[str, Optional[int]]] = None  # (text, cursor byte offset or None=end)
        self.pendingAction: Optional[str] = None
        self.cursor = 0                        # last seen cursor / selection (bytes)
        self.selStart = 0
        self.selEnd = 0
        self.inputActive = False
        self.focusInput = True

    # ---- start / stop (called by the owner) ----------------------------------------------

    def start(self: Self) -> None:
        """Load history and preferences; list the latest history in the output pane."""
        self.loadPrevCommands()
        self.loadPrefs()
        for line in self.prevCommands[-Show_History:]:
            self.addOutput('info', line)

    def stop(self: Self) -> None:
        """Save preferences (the editor's contents too) and history."""
        self.savePrefs()
        if self.prevCommands:
            try:
                with open(history_path(History_Filename), 'w', encoding='utf-8') as fp:
                    for line in self.prevCommands[-Max_History:]:
                        fp.write(line + '\n')
            except OSError as e:
                xp.log(f"{TAG} could not save history: {e}")

    def addHistory(self: Self, line: str) -> None:
        if not self.prevCommands or self.prevCommands[-1] != line:
            self.prevCommands.append(line)
        if len(self.prevCommands) > Max_History:
            del self.prevCommands[:len(self.prevCommands) - Max_History]

    def loadPrefs(self: Self) -> None:
        try:
            with open(history_path(Prefs_Filename), 'r', encoding='utf-8') as fp:
                prefs = json.load(fp)
            self.showKeys = bool(prefs.get('showKeys', False))
            self.hints = bool(prefs.get('hints', True))
            self.fontScale = min(max(float(prefs.get('fontScale', 1.0)), FONT_SCALES[0]), FONT_SCALES[1])
            self.editorMode = bool(prefs.get('editor', False))
            self.editorText = str(prefs.get('editorText', ''))
            name = prefs.get('theme')
            self.setTheme(themes.THEME_NAMES.index(name) if name in themes.THEME_NAMES else DEFAULT_THEME,
                          save=False)
        except (OSError, ValueError, TypeError, AttributeError):
            pass

    def savePrefs(self: Self) -> None:
        try:
            with open(history_path(Prefs_Filename), 'w', encoding='utf-8') as fp:
                json.dump({'showKeys': self.showKeys, 'hints': self.hints, 'fontScale': self.fontScale,
                           'editor': self.editorMode, 'editorText': self.editorText,
                           'theme': themes.THEME_NAMES[self.themeIdx]}, fp)
        except OSError as e:
            xp.log(f"{TAG} could not save preferences: {e}")

    @property
    def themeIdx(self: Self) -> int:
        idx = self.theme.index
        return idx if 0 <= idx < len(themes.THEME_NAMES) else DEFAULT_THEME

    def setTheme(self: Self, idx: int, save: bool = True) -> None:
        self.theme.set(idx if 0 <= idx < len(themes.THEME_NAMES) else DEFAULT_THEME)
        if save:
            self.savePrefs()

    def loadPrevCommands(self: Self) -> None:
        self.prevCommands = []
        try:
            with open(history_path(History_Filename), 'r', encoding='utf-8') as fp:
                for line in fp.read().splitlines():
                    if line.startswith('>>> exit()') or line.strip() in ('>>>', '...', ''):
                        continue
                    self.addHistory(line)
        except OSError:
            pass
        self.prevCommands = self.prevCommands[-Max_History:]
        self.historyIdx = len(self.prevCommands)

    # ---- window ---------------------------------------------------------------------

    # Some actions (reload, quit, close) must not run inside the imgui frame: reloading, for
    # example, deletes this very window. The owner runs them later, from a flight loop.
    def defer(self: Self, action: str) -> None:
        if self.request is not None:
            self.request(action)
        else:
            xp.log(f"{TAG} '{action}' is not available here")

    def newWindow(self: Self, win: Any) -> None:
        """The owner has made a (new) window for this Console: its contents carry on in it."""
        self.win = win
        self.uiFont = None        # fonts belong to a window (its ImGui context): load them again
        self.footerH = None
        self.focusInput = True
        self.scrollToBottom = True

    # ---- drawing --------------------------------------------------------------------

    def draw(self: Self, _windowID: Any, _refCon: Any) -> None:
        # Enter keeps the input active (imgui's default deactivates it for a frame or two, during
        # which xp_imgui hands the keyboard back to X-Plane and fast typing goes to the sim).
        # Per-context setting: this window only.
        imgui.get_io().config_input_text_enter_keep_active = True
        clipboard.use_system()   # ^C, kills and ^V: the system clipboard, shared with Canvas and other apps
        updateColors()
        if self.uiFont is None:
            self.uiFont = load_ui_font()
        imgui.push_font(None, imgui.get_style().font_size_base * self.fontScale)
        try:
            self.drawContents()
        finally:
            imgui.pop_font()

    def drawContents(self: Self) -> None:
        if self.footerH is None:   # first frame: estimate; afterwards, measured
            self.footerH = imgui.get_frame_height_with_spacing() * (1 + len(KEY_HELP)) + 8
        self.drawOutput(-self.footerH)
        y0 = imgui.get_cursor_pos_y()
        imgui.separator()
        self.drawInput()
        self.drawFooter()
        self.footerH = imgui.get_cursor_pos_y() - y0

    def drawOutput(self: Self, height: float) -> None:
        """The output: text drawn and selected as in Canvas's editor -- one line per font size, the
        theme's text-selection color, an I-beam over it -- with the code highlighted."""
        imgui.push_style_color(imgui.Col_.text, COLORS['text'])       # popped after end_child
        imgui.push_style_color(imgui.Col_.child_bg, COLORS['bg'])
        imgui.begin_child('output', imgui.ImVec2(0, height), imgui.ChildFlags_.none,
                          imgui.WindowFlags_.horizontal_scrollbar)
        imgui.pop_style_color()   # child_bg: only needed by begin_child
        # (where the content starts, as drawn -- a borderless child has no window padding -- unscrolled)
        self.outLineX = imgui.get_cursor_screen_pos().x + imgui.get_scroll_x()
        # pick up results from the (threaded) command search; follow them if we're at the bottom
        at_bottom = imgui.get_scroll_y() >= imgui.get_scroll_max_y() - 1
        try:
            while True:
                self.addOutput('out', str(self.asyncQueue.get_nowait()))
                if at_bottom:
                    self.scrollToBottom = True
        except queue.Empty:
            pass

        n = len(self.output)
        line_h = imgui.get_font_size()
        # Bottom-align short output, so new lines appear just above the input like a terminal.
        # (Moved down, not a dummy above: that adds item spacing, overflowing into scrollbars. Only with
        # lines to draw: ImGui requires an item after a cursor move -- here, the text area's button.)
        spare = imgui.get_content_region_avail().y - n * line_h
        if spare > 0 and n:
            imgui.set_cursor_pos_y(imgui.get_cursor_pos_y() + spare)
        origin = imgui.get_cursor_screen_pos()     # line 0's top left (scrolling included)
        x0, base_y = origin.x, origin.y
        width = max(imgui.get_content_region_avail().x, self.outMaxLen * hl.text_width('M') + line_h)

        # The text area: an invisible button takes the mouse (press, drag), as InputText does.
        if n:
            imgui.invisible_button('##text', imgui.ImVec2(width, n * line_h))
            if imgui.is_item_hovered() or imgui.is_item_active():
                imgui.set_mouse_cursor(imgui.MouseCursor_.text_input)
            if imgui.is_item_activated():
                self.outputPress(self.outputHit(x0, base_y, line_h))
            if self.dragging:
                if imgui.is_item_active():
                    self.outEnd = self.outputHit(x0, base_y, line_h)
                    # dragging past the top / bottom edge scrolls
                    mouse_y = imgui.get_mouse_pos().y
                    top = imgui.get_window_pos().y
                    if mouse_y < top:
                        imgui.set_scroll_y(max(0.0, imgui.get_scroll_y() - line_h))
                    elif mouse_y > top + imgui.get_window_height():
                        imgui.set_scroll_y(min(imgui.get_scroll_max_y(), imgui.get_scroll_y() + line_h))
                else:
                    self.dragging = False
            if imgui.is_item_deactivated():
                self.focusInput = True                   # back to typing: ^C copies the selection
                if not self.editorMode:
                    self.setInput(self.inputText, self.cursor)   # (no select-all on refocus)
        self.drawOutputLines(x0, base_y, line_h, n)

        if self.copyNote and imgui.get_time() - self.copyNote[0] < 1.5:
            imgui.begin_tooltip()
            imgee.markdown.text(self.copyNote[1], wrap=False)        # (Markdown: <kbd> keycaps)
            imgui.end_tooltip()

        if self.scrollToBottom:
            imgui.set_scroll_here_y(1.0)
            self.scrollToBottom = False
        imgui.end_child()
        imgui.pop_style_color()   # text

    def outputHit(self: Self, x0: float, base_y: float, line_h: float) -> Tuple[int, int]:
        """(line, column) of the character boundary under the mouse."""
        mouse = imgui.get_mouse_pos()
        n = len(self.output)
        line = int((mouse.y - base_y) // line_h)
        if line < 0:
            return (0, 0)
        if line >= n:
            return (n - 1, len(self.output[-1][1]))
        return (line, hl.column_at(self.output[line][1], mouse.x - x0))

    def outputPress(self: Self, pos: Tuple[int, int]) -> None:
        """A click in the output, as in an InputText: place / extend (Shift) the selection, or select
        a word (double-click) or a line (triple-click)."""
        # Modifiers come from X-Plane: imgui's io.key_shift / key_alt only update on key events
        # while the input field is active, which a mouse click isn't.
        shift, alt = modifiers()
        clicks = imgui.get_mouse_clicked_count(imgui.MouseButton_.left)
        line, col = pos
        text = self.output[line][1]
        self.dragging = False
        if clicks >= 3:
            self.outAnchor, self.outEnd = (line, 0), (line, len(text))
        elif clicks == 2:
            a = b = col
            while a > 0 and (text[a - 1].isalnum() or text[a - 1] == '_'):
                a -= 1
            while b < len(text) and (text[b].isalnum() or text[b] == '_'):
                b += 1
            self.outAnchor, self.outEnd = (line, a), (line, b)
        else:
            if not (shift and self.outAnchor is not None):
                self.outAnchor = pos
                self.dragCodeOnly = alt
            self.outEnd = pos
            self.dragging = True

    def drawOutputLines(self: Self, x0: float, base_y: float, line_h: float, n: int) -> None:
        top = imgui.get_window_pos().y
        first = max(0, int((top - base_y) // line_h))
        last = min(n, int((top + imgui.get_window_height() - base_y) // line_h) + 1)
        if first >= last:
            return
        dl = imgui.get_window_draw_list()
        font = imgui.get_font()
        right = imgui.get_window_pos().x + imgui.get_window_width()
        text_col = imgui.get_color_u32(imgui.Col_.text)
        light = hl.is_light(COLORS['bg'])
        colors = hl.palette(light)
        dim_colors = hl.palette(light, 0.6)

        (l0, c0), (l1, c1) = self.outSelection()
        sel_col = imgui.get_color_u32(imgui.Col_.text_selected_bg)
        newline_w = hl.text_width(' ')            # a selected line end shows as a space, as in InputText
        for i in range(max(first, l0), min(last, l1 + 1)):
            text = self.output[i][1]
            a = c0 if i == l0 else 0
            b = c1 if i == l1 else len(text)
            xa = x0 + hl.text_width(text[:a])
            xb = x0 + hl.text_width(text[:b]) + (newline_w if i != l1 else 0.0)
            if xb > xa:
                y = base_y + i * line_h
                dl.add_rect_filled(imgui.ImVec2(xa, y), imgui.ImVec2(xb, y + line_h), sel_col)

        for i in range(first, last):
            kind, text = self.output[i]
            if not text:
                continue
            y = base_y + i * line_h
            color = COLORS.get(kind)
            col = text_col if color is None else imgui.get_color_u32(color)
            if kind in ('cmd', 'info', 'echo') and is_prompt_line(text) and not re.match(r'>>> [/?:]', text):
                prompt, code = text[:4], text[4:]
                dl.add_text(font, line_h, imgui.ImVec2(x0, y), col, prompt)
                dim = kind != 'cmd'
                hl.draw_line(dl, x0 + hl.text_width(prompt), y, code, code_spans(code),
                             dim_colors if dim else colors, col if dim else text_col, right)
            else:
                dl.add_text(font, line_h, imgui.ImVec2(x0, y), col, text)

    def drawInput(self: Self) -> None:
        io_ = imgui.get_io()
        flags = (imgui.InputTextFlags_.enter_returns_true | imgui.InputTextFlags_.callback_always
                 | imgui.InputTextFlags_.callback_history | imgui.InputTextFlags_.callback_completion)

        # Our own Ctrl shortcuts. Only ^A clashes with an imgui shortcut (select all), and the
        # callback runs after imgui's key handling, so ours wins. ^V (and ^Y) is handled here entirely:
        # the field is read-only for that one frame so imgui doesn't paste as well (nor redo, for ^Y).
        pasteLines = None
        lock = imgui.internal.InputFlagsPrivate_.lock_this_frame
        self.readOnlyFrame = False
        if self.nextAction is not None:
            self.pendingAction, self.nextAction = self.nextAction, None
        listKeys = self.inputActive and self.completionKeys(io_)
        if listKeys:
            pass                                       # the completion list had this frame's keys
        elif self.inputActive and io_.key_alt and not io_.key_ctrl:
            for key, action in ALT_ACTIONS:
                if imgui.is_key_pressed(key):
                    if key == imgui.Key.backspace:
                        # imgui owns Backspace in an active field (and would delete a character first):
                        # it ignores this frame's keys, and the word is killed on the next frame.
                        self.readOnlyFrame = True
                        self.nextAction = action
                    else:
                        self.pendingAction = action
        if (self.inputActive and not listKeys and io_.key_shift and not io_.key_ctrl and not io_.key_alt
                and imgui.is_key_pressed(imgui.Key.tab)):
            self.pendingAction = 'dedent'
            imgui.internal.set_key_owner(imgui.Key.tab, imgui.get_id('##tabOwner'), lock)   # (not navigation)
        if listKeys:
            pass
        elif self.inputActive and io_.key_ctrl and io_.key_shift and imgui.is_key_pressed(imgui.Key.minus):
            clipboard.undo(imgui.get_id('##editor' if self.editorMode else '##input'))   # ^_: imgui's undo
        elif self.inputActive and io_.key_ctrl:
            for key, action in CTRL_ACTIONS:
                if imgui.is_key_pressed(key):
                    self.pendingAction = action
            if imgui.is_key_pressed(imgui.Key.g, repeat=False):
                self.cancel()
            if imgui.is_key_pressed(imgui.Key.c, repeat=False) and self.outputHasSelection():
                # The output's selection -- unless the field has one of its own (imgui copies that)
                if not (self.edHasSel if self.editorMode else self.selStart != self.selEnd):
                    self.copySelection(self.dragCodeOnly)
                    # Not imgui's ^C as well: in a single-line field with no selection it copies the WHOLE
                    # line (usually empty), over what was just copied (imgui_widgets.cpp, is_copy).
                    imgui.internal.set_key_owner(imgui.Key.c, imgui.get_id('##copyOwner'), lock)
            if imgui.is_key_pressed(imgui.Key.v, repeat=False) or imgui.is_key_pressed(imgui.Key.y, repeat=False):
                pasteLines = self.pastedLines(paste.getClipboard())   # ^V, or ^Y (as in Emacs: not imgui's redo)
                self.readOnlyFrame = True
            if imgui.is_key_pressed(imgui.Key.r, repeat=False):
                self.defer('reload')
            if imgui.is_key_pressed(imgui.Key.q, repeat=False):
                self.defer('quit')
            if imgui.is_key_pressed(imgui.Key.l, repeat=False):
                if self.editorMode and self.editorText:
                    self.pendingEditorClear = True     # ^L in the editor: clear it ...
                else:
                    self.clearOutput()                 # ... and again (empty): the output
            if imgui.is_key_pressed(imgui.Key.m, repeat=False):
                self.toggleEditor()
            if imgui.is_key_pressed(imgui.Key.s) and not self.editorMode:
                if self.searching:
                    self.searchSel += 1            # older match
                else:
                    self.startSearch()
            if imgui.is_key_pressed(imgui.Key.equal) or imgui.is_key_pressed(imgui.Key.keypad_add):
                self.zoom(+1)
            if (imgui.is_key_pressed(imgui.Key.minus) and not io_.key_shift) \
                    or imgui.is_key_pressed(imgui.Key.keypad_subtract):
                self.zoom(-1)
            if imgui.is_key_pressed(imgui.Key._0, repeat=False):  # pylint: disable=protected-access
                self.zoom(0)

        # imgui's own Esc (revert the line to what it was when the field was activated, and
        # deactivate) is never wanted here, so we own the key while the field is active. It cancels a ^S
        # search, as ^G does, or closes the completion list. (In X-Plane, plain Esc is bound to
        # sim/operation/show_menu and never reaches the window; fn-Esc and Alt-Esc do.)
        if self.inputActive:
            if imgui.is_key_pressed(imgui.Key.escape, repeat=False) and self.searching:
                self.endSearch(None)                   # cancel: back to the line before ^S
            imgui.internal.set_key_owner(imgui.Key.escape, imgui.get_id('##escOwner'), lock)

        if self.editorMode:
            self.drawEditor(pasteLines)
            return

        imgui.align_text_to_frame_padding()
        # The prompt and the code line up with the output's: the prompt where output lines start, and the
        # field placed so its first character is under the first character of the code above (the output
        # draws "PROMPT + code" in this same font, so this holds at any font size).
        align = not self.searching and self.outLineX is not None
        if align:
            winX = imgui.get_window_pos().x
            imgui.set_cursor_pos_x(self.outLineX - winX)
        if self.searching:
            imgui.text_colored(COLORS['hint'], 'search:')
        else:
            imgui.text_colored(COLORS['cmd'], self.prompt.rstrip())
        imgui.same_line()
        if align:   # (the prompt's "..."/">>>" is a character shorter than PROMPT: room for the frame padding)
            codeX = self.outLineX + hl.text_width(PROMPT)
            imgui.set_cursor_pos_x(codeX - imgui.get_style().frame_padding.x - winX)
        if self.focusInput:
            imgui.set_keyboard_focus_here()
            self.focusInput = False
        do_width = self.uiButtonWidth('Do')
        imgui.set_next_item_width(-(do_width + imgui.get_style().item_spacing.x))
        if self.readOnlyFrame:
            flags |= imgui.InputTextFlags_.read_only      # ^V / Alt+Backspace: ours (next frame), not imgui's
        highlighted = not self.searching
        if highlighted:                          # imgui's text transparent: highlighted over it (as Canvas)
            imgui.push_style_color(imgui.Col_.text, 0)
            wid = imgui.get_id('##input')
        entered, self.inputText = imgui.input_text('##input', self.inputText, flags, self.inputCallback)
        if highlighted:
            imgui.pop_style_color()
            hl.overlay_input(wid, self.inputText, list(code_spans(self.inputText)), self.codeColors())
        self.inputActive = imgui.is_item_active()
        inputMin = imgui.get_item_rect_min()
        imgui.same_line()
        execute = self.uiButton('Do') or entered
        if self.completionEnter:                       # Enter chose a completion: it doesn't run the line
            self.completionEnter = False
            execute = False
            self.focusInput = True                     # (Enter deactivates the field)

        # Enter first: imgui reports the field inactive on the Enter frame itself, which would
        # otherwise look like "clicked away".
        if self.searching and execute:
            matches = self.historyMatches()
            self.endSearch(matches[self.searchSel] if matches else None)   # Enter: use, don't run
            execute = False
            self.focusInput = True
        elif self.searching and not self.inputActive and not self.focusInput:
            self.endSearch(None)                       # clicked away: cancel the search
        if pasteLines:
            self.paste(pasteLines)
        if execute:
            line = self.prompt + self.inputText
            self.setInput('')
            self.scrollToBottom = True
            try:
                self.try_execute(line)
            except SystemExit:
                self.defer('close')       # exit(): close the window (reopened from the menu / command)
            except Exception as e:  # pylint: disable=broad-except
                xp.log(f"{TAG} Caught exception after try_execute: {e}")
            self.focusInput = True
            self.sigCache = {}   # definitions may have changed
        before = self.inputText.encode('utf-8')[:self.cursor].decode('utf-8', errors='ignore')
        self.completions.update(token_before(before), 0, self.inputActive or self.focusInput)
        if self.inputActive and self.searching:
            self.drawSearch(inputMin)
        elif self.completions:                         # above the input line, where the hint goes
            state = imgui.internal.get_input_text_state(imgui.get_id('##input')) if self.inputActive else None
            x0 = inputMin.x + imgui.get_style().frame_padding.x - (state.scroll.x if state is not None else 0.0)
            token = token_before(before)
            self.completions.draw(x0 + hl.text_width(before[:len(before) - len(token)]), inputMin.y - 2, token,
                                  above=True)
        elif self.inputActive and not execute:
            self.drawHint(inputMin, before)

    # ---- editing actions shared by the input line and the editor ---------------------------

    def cancel(self: Self) -> None:
        """^G: cancel the ^S search, hide the hint (until the next call), clear the output's selection.
        (The field's own selection is cleared by the 'cancel' action, in its callback.)"""
        if self.searching:
            self.endSearch(None)
        self.hintHidden = True
        self.outAnchor = self.outEnd = None

    def kill(self: Self, text: str) -> None:
        """Cut text goes to the clipboard -- each cut replacing what is there (consecutive cuts don't add up)."""
        self.killed = text
        if self.killed:
            imgui.set_clipboard_text(self.killed)

    @staticmethod
    def dedent(data: imgui.InputTextCallbackData, b: bytes, cur: int, lineStart: int) -> int:
        """Shift+Tab: remove the current line's indentation back to the previous multiple of 4 (as Canvas
        does) -> the new cursor (byte offsets; the line starts at lineStart)."""
        spaces = len(b[lineStart:]) - len(b[lineStart:].lstrip(b' '))
        n = min(spaces, (spaces % 4) or 4)
        if n:
            data.delete_chars(lineStart, n)
        return max(lineStart, cur - n)

    def wordAction(self: Self, data: imgui.InputTextCallbackData, action: Optional[str], b: bytes, cur: int,
                   lineStart: int, lineEnd: int) -> Optional[int]:
        """Alt+F Alt+B Alt+D Alt+Backspace and ^T, in the input line or the editor (byte offsets; the
        current line is b[lineStart:lineEnd]). -> the new cursor, or None: not one of these."""
        if action not in ('wordForward', 'wordBack', 'killWord', 'killWordBack', 'transpose'):
            return None
        s = b.decode('utf-8', errors='ignore')
        i = len(b[:cur].decode('utf-8', errors='ignore'))

        def at(k: int) -> int:                           # character index -> byte offset
            return len(s[:k].encode('utf-8'))
        if action == 'wordForward':
            return at(word_end(s, i))
        if action == 'wordBack':
            return at(word_start(s, i))
        if action == 'killWord':
            j = word_end(s, i)
            self.kill(s[i:j])
            data.delete_chars(cur, at(j) - cur)
            return cur
        if action == 'killWordBack':
            j = word_start(s, i)
            self.kill(s[j:i])
            data.delete_chars(at(j), cur - at(j))
            return at(j)
        # transpose: the characters either side of the cursor (at the end of a line: the last two)
        ls = len(b[:lineStart].decode('utf-8', errors='ignore'))
        le = len(b[:lineEnd].decode('utf-8', errors='ignore'))
        a = i - 2 if i == le else i - 1
        if a < ls or a + 2 > le:
            return cur
        pair = s[a:a + 2]
        data.delete_chars(at(a), at(a + 2) - at(a))
        data.insert_chars(at(a), pair[::-1])
        return at(a + 2)

    # ---- multi-line editor (^M) --------------------------------------------------------

    def toggleEditor(self: Self) -> None:
        self.completions.close()
        self.editorMode = not self.editorMode
        if self.editorMode:
            if self.searching:
                self.endSearch(None)
            # carry over a block being typed at '... ', and the current line
            carried = self.partialCommand + ([self.inputText] if self.inputText.strip() else [])
            if carried:
                self.editorText = (self.editorText.rstrip('\n') + '\n' if self.editorText.strip() else '') \
                    + '\n'.join(carried)
                self.partialCommand = []
                self.prompt = PROMPT
                self.setInput('')
        self.focusInput = True
        self.savePrefs()

    def drawEditor(self: Self, pasteLines: Optional[List[str]]) -> None:
        style = imgui.get_style()
        flags = (imgui.InputTextFlags_.enter_returns_true | imgui.InputTextFlags_.callback_always
                 | imgui.InputTextFlags_.allow_tab_input)
        if self.readOnlyFrame:
            flags |= imgui.InputTextFlags_.read_only      # ^V / Alt+Backspace: ours (next frame), not imgui's
        self.edTabPressed = self.inputActive and imgui.is_key_pressed(imgui.Key.tab)
        rows = min(max(self.editorText.count('\n') + 2, EDITOR_ROWS[0]), EDITOR_ROWS[1])
        height = min(rows * imgui.get_text_line_height() + style.frame_padding.y * 2,
                     imgui.get_window_height() * 0.5)
        runW = self.uiButtonWidth('Run')
        if self.focusInput:
            imgui.set_keyboard_focus_here()
            self.focusInput = False
            self.edCursorToEnd = True     # imgui starts a focused multi-line field at the top
        # Enter: new line; Ctrl+Enter returns True (run)
        wid = imgui.get_id('##editor')
        imgui.push_style_color(imgui.Col_.text, 0)   # imgui's text transparent: highlighted over it (as Canvas)
        run, self.editorText = imgui.input_text_multiline('##editor', self.editorText,
                                                          imgui.ImVec2(-(runW + style.item_spacing.x), height),
                                                          flags, self.editorCallback)
        imgui.pop_style_color()
        self.inputActive = imgui.is_item_active()
        overlay = hl.overlay_multiline('##editor', wid, self.editorText, block_spans(self.editorText),
                                       self.codeColors(), self.inputActive)
        b = self.editorText.encode('utf-8')
        lineStart = b.rfind(b'\n', 0, self.edCursor) + 1
        before = b[lineStart:self.edCursor].decode('utf-8', errors='ignore')
        line = b.count(b'\n', 0, self.edCursor)
        self.completions.update(token_before(before), line, self.inputActive)
        if self.completions and overlay is not None:     # above the cursor's line (the editor is at the bottom)
            _child, x0, y0 = overlay
            token = token_before(before)
            self.completions.draw(x0 + hl.text_width(before[:len(before) - len(token)]),
                                  y0 + line * imgui.get_font_size(), token, above=True)
        edMin = imgui.get_item_rect_min()
        imgui.same_line()
        run = self.uiButton('Run') or run
        timed_tooltip.text_md('Run the editor contents (<kbd>Ctrl+Enter</kbd>)')
        if pasteLines:
            self.pendingInsert = editor_paste_text(pasteLines)
        if run:
            try:
                self.runBlock(self.editorText)
            except SystemExit:
                self.defer('close')       # exit(): close the window (reopened from the menu / command)
            except Exception as e:  # pylint: disable=broad-except
                xp.log(f"{TAG} Caught exception after runBlock: {e}")
            self.focusInput = True     # Ctrl+Enter deactivates a multi-line field
            self.sigCache = {}
        elif self.inputActive and not self.completions:
            self.drawHint(edMin, before)

    @staticmethod
    def codeColors() -> Dict[str, int]:
        """Highlight colors for the input line / editor (on the theme's frame background)."""
        return hl.palette(hl.is_light(imgui.get_style().color_(imgui.Col_.frame_bg)))

    def editorCallback(self: Self, data: imgui.InputTextCallbackData) -> int:
        if self.pendingEditorClear:                      # ^L
            self.pendingEditorClear = False
            data.delete_chars(0, data.buf_text_len)
            self.edGoalCol = None
        if self.edCursorToEnd:
            self.edCursorToEnd = False
            data.cursor_pos = data.selection_start = data.selection_end = data.buf_text_len
        if self.pendingInsert is not None:                # ^V
            text, self.pendingInsert = self.pendingInsert, None
            if data.has_selection():
                s0, s1 = sorted((data.selection_start, data.selection_end))
                data.delete_chars(s0, s1 - s0)
            data.insert_chars(data.cursor_pos, text)
            data.selection_start = data.selection_end = data.cursor_pos
        b = data.buf.encode('utf-8')  # type: ignore[attr-defined]
        cur = data.cursor_pos
        if self.edTabPressed:
            # allow_tab_input has just inserted a tab: replace it with completion / indentation
            self.edTabPressed = False
            if cur > 0 and b[cur - 1:cur] == b'\t':
                data.delete_chars(cur - 1, 1)
                b = data.buf.encode('utf-8')  # type: ignore[attr-defined]
                cur = data.cursor_pos
                self.complete(data, b, b.rfind(b'\n', 0, cur) + 1)
                b = data.buf.encode('utf-8')  # type: ignore[attr-defined]
                cur = data.cursor_pos

        action, self.pendingAction = self.pendingAction, None
        if action is not None:
            # From where the cursor was before this frame's key: imgui's own Ctrl+A (select
            # all) has already moved it to the end of the buffer.
            cur = min(self.edCursor, len(b))
        lineStart = b.rfind(b'\n', 0, cur) + 1
        lineEnd = b.find(b'\n', cur)
        lineEnd = len(b) if lineEnd < 0 else lineEnd
        if action == 'home':
            cur = lineStart
        elif action == 'end':
            cur = lineEnd
        elif action == 'forward':
            cur = next_boundary(b, cur)
        elif action == 'back':
            cur = prev_boundary(b, cur)
        elif action == 'delete':
            if cur < len(b):
                data.delete_chars(cur, next_boundary(b, cur) - cur)
        elif action == 'kill':                           # to end of line; at the end, join lines
            if cur < lineEnd:
                self.kill(b[cur:lineEnd].decode('utf-8', errors='ignore'))
                data.delete_chars(cur, lineEnd - cur)
            elif cur < len(b):
                self.kill('\n')
                data.delete_chars(cur, 1)
        elif action == 'dedent':
            cur = self.dedent(data, b, cur, lineStart)
        elif action == 'complete':
            cur = self.acceptCompletion(data, b, cur, lineStart)
        elif action == 'keepCursor':
            pass                                         # (Up / Down chose in the list: imgui moved the cursor)
        elif (moved := self.wordAction(data, action, b, cur, lineStart, lineEnd)) is not None:
            cur = moved
        elif action in ('next', 'prev'):                 # down / up a line, keeping the column
            # the goal column survives a run of ^N / ^P across shorter lines, as in emacs
            col = self.edGoalCol if (self.edGoalCol is not None and cur == self.edVertCursor) \
                else len(b[lineStart:cur].decode('utf-8', errors='ignore'))
            if action == 'next':
                if lineEnd >= len(b):
                    start, end = lineStart, lineEnd          # last line: stay on it
                else:
                    start = lineEnd + 1
                    end = b.find(b'\n', start)
                    end = len(b) if end < 0 else end
            elif lineStart == 0:
                start, end = 0, lineEnd                      # first line: stay on it
            else:
                end = lineStart - 1
                start = b.rfind(b'\n', 0, end) + 1
            line = b[start:end].decode('utf-8', errors='ignore')
            cur = start + len(line[:col].encode('utf-8'))
            self.edGoalCol = col
            self.edVertCursor = cur
        if action is not None:
            data.cursor_pos = cur
            data.selection_start = data.selection_end = cur
        self.edCursor = data.cursor_pos
        self.edHasSel = data.has_selection()
        return 0

    def runBlock(self: Self, text: str) -> None:
        """Run the editor contents as a module. The output pane gets a '>>> ' / '... '
        transcript (so it copies and pastes back like typed input), and, as at the prompt,
        the value of a final expression is displayed."""
        text = text.expandtabs(4).rstrip()
        if not text.strip():
            return
        self.runCount += 1
        fname = f'<editor-{self.runCount}>'
        srcLines = text.split('\n')
        linecache.cache[fname] = (len(text), None, [line + '\n' for line in srcLines], fname)  # for tracebacks
        try:
            tree: Optional[ast.Module] = ast.parse(text, fname, 'exec')
            starts = {min([n.lineno] + [d.lineno for d in getattr(n, 'decorator_list', [])]) for n in tree.body}
        except SyntaxError:
            tree, starts = None, {1}
        for i, line in enumerate(srcLines, 1):
            echo = (PROMPT if i in starts else CONTINUE) + line
            self.addOutput('cmd', echo)
            if line.strip():
                self.addHistory(echo)
        if tree is not None and tree.body and hasattr(tree.body[-1], 'body'):
            self.addOutput('cmd', CONTINUE)             # close the final block, as typed input would
        self.historyIdx = len(self.prevCommands)
        self.scrollToBottom = True

        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(stdout):
            try:
                if tree is None:
                    compile(text, fname, 'exec')        # raises the SyntaxError
                elif tree.body and isinstance(tree.body[-1], ast.Expr):
                    exec(compile(ast.Module(tree.body[:-1], []), fname, 'exec'), self.namespace)  # pylint: disable=exec-used
                    value = eval(compile(ast.Expression(tree.body[-1].value), fname, 'eval'),  # pylint: disable=eval-used
                                 self.namespace)
                    sys.displayhook(value)
                else:
                    exec(compile(tree, fname, 'exec'), self.namespace)  # pylint: disable=exec-used
            except SyntaxError as e:
                print(''.join(traceback.format_exception_only(type(e), e)).rstrip(), file=sys.stderr)
            except Exception as e:  # pylint: disable=broad-except
                if isinstance(e, SystemExit):
                    raise
                e_type, value, tb = sys.exc_info()
                traceback.print_exception(e_type, value, tb.tb_next if tb else tb)  # skip this frame
        out = stdout.getvalue().rstrip()
        if out:
            self.addOutput('out', out)
        err = stderr.getvalue().rstrip()
        if err:
            self.addOutput('err', err)

    # ---- signature hints ------------------------------------------------------------

    def signature(self: Self, dotted: str) -> Optional[Signature]:
        """The signature hint for dotted (devel.code_assist), cached until the next execute."""
        return find_signature(dotted, self.namespace, self.sigCache)

    def drawHint(self: Self, inputMin: imgui.ImVec2, before: str) -> None:
        """before: the current line, up to the cursor."""
        if not self.hints:
            return
        ctx = call_context(before)
        if ctx is None or ctx.name != self.hintName:   # left the call (or a new one): show again
            self.hintHidden = False
            self.hintName = ctx.name if ctx else ''
        if ctx is None or self.hintHidden:
            return
        sig = self.signature(ctx.name)
        if sig is None:
            return
        # just above the input line, over the bottom of the output pane
        imgui.set_next_window_pos(imgui.ImVec2(inputMin.x, inputMin.y - 4), imgui.Cond_.always, imgui.ImVec2(0, 1))
        if not popup.begin_tooltip():
            return
        maxW = min(imgui.get_font_size() * 50, max(200.0, imgui.get_io().display_size.x - inputMin.x - 20))
        imgui.push_text_wrap_pos(imgui.get_cursor_pos_x() + maxW)
        if sig.params is not None:
            cur = current_param(sig.params, ctx)
            pieces: List[Tuple[str, Optional[imgui.ImVec4]]] = [(ctx.name + '(', None)]
            for i, p in enumerate(sig.params):
                pieces.append((p.text + (', ' if i < len(sig.params) - 1 else ''), COLORS['hint'] if i == cur else None))
            pieces.append((')' + (f' -> {sig.ret}' if sig.ret else ''), None))
            self.flow(pieces, maxW)
            if sig.overloads:
                imgui.text_colored(COLORS['info'], f'(+{sig.overloads} more overload{"s" if sig.overloads > 1 else ""})')
        if sig.doc:
            if sig.params is not None:
                imgui.separator()
            imgui.text_wrapped(sig.doc)
        imgui.pop_text_wrap_pos()
        imgui.end_tooltip()

    @staticmethod
    def flow(pieces: List[Tuple[str, Optional[imgui.ImVec4]]], maxW: float) -> None:
        """Lay text pieces out left to right, wrapping (indented) between pieces."""
        startX = imgui.get_cursor_pos_x()
        indent = imgui.calc_text_size('    ').x
        x = 0.0
        for i, (text, color) in enumerate(pieces):
            w = imgui.calc_text_size(text).x
            if i:
                if x + w > maxW:
                    x = indent
                    imgui.set_cursor_pos_x(startX + indent)
                else:
                    imgui.same_line(0, 0)
            if color is None:
                imgui.text_unformatted(text)
            else:
                imgui.text_colored(color, text)
            x += w

    # Do and Run: the buttons' font, at the input's size (so the button is as tall as the field beside it)
    def uiButtonWidth(self: Self, label: str) -> float:
        if self.uiFont is not None:
            imgui.push_font(self.uiFont, imgui.get_font_size())
        w = imgui.calc_text_size(label).x + style_pad_x() * 2
        if self.uiFont is not None:
            imgui.pop_font()
        return w

    def uiButton(self: Self, label: str) -> bool:
        if self.uiFont is not None:
            imgui.push_font(self.uiFont, imgui.get_font_size())
        pressed = imgui.button(label)
        if self.uiFont is not None:
            imgui.pop_font()
        return pressed

    def drawFooter(self: Self) -> None:
        # In Canvas's style: its font, theme selector and ImGee (Markdown) tooltips.
        if self.uiFont is not None:
            imgui.push_font(self.uiFont, UI_FONT_SIZE * self.fontScale)
        try:
            self.drawFooterContents()
        finally:
            if self.uiFont is not None:
                imgui.pop_font()

    def drawFooterContents(self: Self) -> None:
        # The footer is anchored to the bottom of the window: the pinned key table goes above
        # the controls, so they stay on the bottom row (under the mouse) as it opens and closes.
        # As Canvas's status bar: [Line | Editor] at the left; the gear and ? at the right.
        if self.showKeys:
            self.drawKeyTable()
        changed, mode = imgee.toggle_buttons('##mode', bool(self.editorMode), 'Line', 'Editor',
                                                allow_mouse_wheel=False)
        if changed and bool(mode) != self.editorMode:
            self.toggleEditor()
        timed_tooltip.text_md('**Line**: one line at a time, as the Python REPL.\n\n'
                        '**Editor**: multi-line (<kbd>Ctrl+M</kbd> switches): <kbd>Enter</kbd> for a new line, '
                        '<kbd>Ctrl+Enter</kbd> (or Run) runs it all')

        style = imgui.get_style()
        sq = imgui.get_frame_height()                          # the gear and ? are square
        imgui.same_line()
        imgui.set_cursor_pos_x(max(imgui.get_cursor_pos_x(),
                                   imgui.get_window_width() - style.window_padding.x - 2 * sq - style.item_spacing.x))
        self.drawSettingsButton()
        imgui.same_line()
        self.drawHelpButton()

    def drawSettingsButton(self: Self) -> None:
        """The gear: Hints, theme, font size -- set once, so out of the way (as Canvas's)."""
        if imgee.icon_button('##settings_btn', 'gear'):
            imgee.open_popup_at_item('##settings', imgee.PopupAnchor.above_item, imgee.PopupAlign.auto)
        if not imgui.is_popup_open('##settings'):
            timed_tooltip.text_md('Settings: hints, theme, font size')
        if imgee.begin_anchored_popup('##settings'):
            changed, self.hints = imgui.checkbox('Signature hints', self.hints)
            if changed:
                self.savePrefs()
            tips.long_md(HINTS_HELP)                  # (long text: displayed twice as long)

            imgui.align_text_to_frame_padding()
            imgui.text('Theme')
            imgui.same_line()
            changed, idx = imgee.select_pulldown('##theme', self.themeIdx, themes.THEME_NAMES, themes.THEME_TIPS,
                                                   THEME_W * self.fontScale, anchor=imgee.PopupAnchor.above_item)
            if changed:
                self.setTheme(idx)

            imgui.align_text_to_frame_padding()
            imgui.text('Font size')
            imgui.same_line()
            if imgui.button('-##font_smaller'):
                self.zoom(-1)
            imgui.same_line()
            if imgui.button(f'{round(self.fontScale * 100)}%##font_reset'):
                self.zoom(0)
            timed_tooltip.text_md('Back to 100% (<kbd>Ctrl+0</kbd>)')
            imgui.same_line()
            if imgui.button('+##font_larger'):
                self.zoom(1)
            timed_tooltip.text_md('<kbd>Ctrl+=</kbd> / <kbd>Ctrl+-</kbd> in the input')
            imgui.end_popup()
        elif self.settingsWasOpen:
            self.focusInput = True    # closed: back to typing (not while open: focusing the input closes it)
        self.settingsWasOpen = imgui.is_popup_open('##settings')

    def drawHelpButton(self: Self) -> None:
        """?: hover for the key table; click for Pin key table / Documentation (as Canvas's)."""
        sq = imgui.get_frame_height()
        if imgui.button('?##help_btn', imgui.ImVec2(sq, sq)):
            imgee.open_popup_at_item('##help', imgee.PopupAnchor.above_item, imgee.PopupAlign.auto)
        if not imgui.is_popup_open('##help') and not self.showKeys and imgui.is_item_hovered():
            width = imgui.get_window_width() - 2 * imgui.get_style().window_padding.x   # as wide as pinned
            imgui.begin_tooltip()
            self.drawKeyTable(width)
            imgui.text_colored(COLORS['info'], 'Click ? to pin this table, or for the documentation.')
            imgui.end_tooltip()
        if imgee.begin_anchored_popup('##help'):
            clicked, _ = imgui.menu_item('Pin key table', '', self.showKeys)
            if clicked:
                self.showKeys = not self.showKeys
                self.savePrefs()
                self.focusInput = True    # (the menu closes on the click)
            if imgui.menu_item_simple('Documentation'):
                webbrowser.open(HELP_URL)
            timed_tooltip.text_md('XPPython3 documentation (opens in your browser)')
            imgui.end_popup()

    @staticmethod
    def drawKeyTable(width: float = 0.0) -> None:
        """The key table: the window's width (pinned), or `width` -- in a tooltip, which sizes itself to its
        contents and would squeeze the wrapping columns to almost nothing."""
        if imgui.begin_table('keys', len(KEY_COLUMNS), imgui.TableFlags_.sizing_stretch_same,
                             imgui.ImVec2(width, 0)):
            for title in KEY_COLUMNS:
                imgui.table_setup_column(title)
            imgui.table_headers_row()
            for row in KEY_HELP:
                imgui.table_next_row()
                for text in row:
                    imgui.table_next_column()
                    imgui.push_style_color(imgui.Col_.text, COLORS['info'])
                    imgee.markdown.text(text)    # (Markdown: <kbd> keycaps; wrapped in narrow columns)
                    imgui.pop_style_color()
            imgui.end_table()

    def inputCallback(self: Self, data: imgui.InputTextCallbackData) -> int:
        b = data.buf.encode('utf-8')  # type: ignore[attr-defined]
        if data.event_flag == imgui.InputTextFlags_.callback_history:
            if self.completions:
                return 0                               # Up / Down choose in the completion list
            if self.searching:
                self.searchSel += 1 if data.event_key == imgui.Key.up_arrow else -1
            else:
                self.applyHistory(data, -1 if data.event_key == imgui.Key.up_arrow else 1)
            return 0
        if data.event_flag == imgui.InputTextFlags_.callback_completion:
            if not self.searching and not self.completions:   # (open: Tab accepts, in callback_always)
                self.complete(data, b)
            return 0

        # callback_always
        if self.pendingSet is not None:
            text, cursor = self.pendingSet
            self.pendingSet = None
            data.delete_chars(0, data.buf_text_len)
            data.insert_chars(0, text)
            nb = len(text.encode('utf-8'))
            data.cursor_pos = nb if cursor is None else min(cursor, nb)
            data.selection_start = data.selection_end = data.cursor_pos
            b = text.encode('utf-8')

        action, self.pendingAction = self.pendingAction, None
        cur = data.cursor_pos
        if action == 'home':
            cur = 0
        elif action == 'end':
            cur = len(b)
        elif action == 'forward':
            cur = next_boundary(b, cur)
        elif action == 'back':
            cur = prev_boundary(b, cur)
        elif action == 'delete':
            if cur < len(b):
                data.delete_chars(cur, next_boundary(b, cur) - cur)
        elif action == 'kill':
            if cur < len(b):
                self.kill(b[cur:].decode('utf-8', errors='ignore'))
                data.delete_chars(cur, len(b) - cur)
        elif action == 'dedent':
            cur = self.dedent(data, b, cur, 0)
        elif action == 'complete':
            cur = self.acceptCompletion(data, b, cur, 0)
        elif action == 'keepCursor':
            pass
        elif (moved := self.wordAction(data, action, b, cur, 0, len(b))) is not None:
            cur = moved
        elif action in ('next', 'prev') and self.searching:
            self.searchSel += 1 if action == 'prev' else -1
            action = None
        elif action in ('next', 'prev'):
            cur = self.applyHistory(data, 1 if action == 'next' else -1)
        if action is not None:
            data.cursor_pos = cur
            data.selection_start = data.selection_end = cur

        self.cursor = data.cursor_pos
        self.selStart = min(data.selection_start, data.selection_end)
        self.selEnd = max(data.selection_start, data.selection_end)
        return 0

    # ---- ^S history search ------------------------------------------------------------

    def startSearch(self: Self) -> None:
        self.completions.close()
        self.searching = True
        self.searchSaved = self.inputText
        self.searchQuery = ''
        self.searchSel = 0
        self.setInput('')

    def endSearch(self: Self, result: Optional[str]) -> None:
        """Leave search mode: result goes on the input line (None: restore the line before ^S)."""
        self.searching = False
        self.setInput(self.searchSaved if result is None else result)
        self.historyIdx = len(self.prevCommands)

    def historyMatches(self: Self) -> List[str]:
        """History entries (code only) containing the query, newest first, without duplicates."""
        q = self.inputText.lower()
        if q != self.searchQuery:
            self.searchQuery = q
            self.searchSel = 0
        seen = set()
        out = []
        for entry in reversed(self.prevCommands):
            code = entry[4:]
            if code.strip() and code not in seen and q in code.lower():
                seen.add(code)
                out.append(code)
        self.searchSel = min(max(self.searchSel, 0), max(len(out) - 1, 0))
        return out

    def drawSearch(self: Self, inputMin: imgui.ImVec2) -> None:
        matches = self.historyMatches()
        imgui.set_next_window_pos(imgui.ImVec2(inputMin.x, inputMin.y - 4), imgui.Cond_.always, imgui.ImVec2(0, 1))
        if not popup.begin_tooltip():
            return
        q = self.inputText
        if not matches:
            imgui.text_colored(COLORS['info'], f'No history matches {q!r}' if q else 'No history yet')
        else:
            start = (self.searchSel // SEARCH_ROWS) * SEARCH_ROWS
            shown = matches[start:start + SEARCH_ROWS]
            for j in reversed(range(len(shown))):     # newest at the bottom, next to the input
                idx = start + j
                text = shown[j] if len(shown[j]) <= 100 else shown[j][:99] + '…'
                selected = idx == self.searchSel
                imgui.text_colored(COLORS['hint'] if selected else COLORS['info'], '>' if selected else ' ')
                imgui.same_line()
                self.drawHighlighted(text, q, None if selected else COLORS['info'])
        imgui.separator()
        count = f'{self.searchSel + 1} of {len(matches)}  ·  ' if matches else ''
        imgui.push_style_color(imgui.Col_.text, COLORS['info'])
        imgee.markdown.text(f'{count}<kbd>Enter</kbd>: use  ·  <kbd>Ctrl+S</kbd> <kbd>↑</kbd>: older  <kbd>↓</kbd>: newer  ·  '
                      '<kbd>Ctrl+G</kbd>: cancel', wrap=False)
        imgui.pop_style_color()
        imgui.end_tooltip()

    @staticmethod
    def drawHighlighted(text: str, query: str, color: Optional[imgui.ImVec4]) -> None:
        """text with each (case-insensitive) occurrence of query highlighted."""
        pieces: List[Tuple[str, bool]] = []
        if query:
            low, ql, i = text.lower(), query.lower(), 0
            while True:
                j = low.find(ql, i)
                if j < 0:
                    break
                pieces += [(text[i:j], False), (text[j:j + len(ql)], True)]
                i = j + len(ql)
            pieces.append((text[i:], False))
        else:
            pieces = [(text, False)]
        first = True
        for piece, hit in pieces:
            if not piece:
                continue
            if not first:
                imgui.same_line(0, 0)
            first = False
            if hit:
                imgui.text_colored(COLORS['hint'], piece)
            elif color is None:
                imgui.text_unformatted(piece)
            else:
                imgui.text_colored(color, piece)
        if first:
            imgui.text_unformatted('')

    def zoom(self: Self, step: int) -> None:
        """^= / ^- change the font size by 10%; ^0 resets it."""
        scale = 1.0 if step == 0 else round(self.fontScale + 0.1 * step, 2)
        self.fontScale = min(max(scale, FONT_SCALES[0]), FONT_SCALES[1])
        self.footerH = None          # re-measure the footer at the new size
        self.copyNote = (imgui.get_time(), f'Font size {round(self.fontScale * 100)}%')
        self.savePrefs()

    def complete(self: Self, data: imgui.InputTextCallbackData, b: bytes, lineStart: int = 0) -> None:
        """<Tab>: indent at the start of a line, otherwise complete the name before the cursor, like the
        python REPL (rlcompleter: names, attributes, keywords, builtins): as far as the matches agree, and
        when several match, the completion list (as Canvas's).
        lineStart: byte offset of the current line (the multi-line editor)."""
        cur = data.cursor_pos
        before = b[lineStart:cur].decode('utf-8', errors='replace')
        if before.strip() == '':
            data.insert_chars(cur, ' ' * (4 - len(before) % 4))
            return
        token = token_before(before)
        if not token:
            return
        matches = code_assist.complete(token, self.namespace)
        if not matches:
            return
        common = os.path.commonprefix(matches)
        if len(common) > len(token):
            tb = len(token.encode('utf-8'))
            data.delete_chars(cur - tb, tb)
            data.insert_chars(cur - tb, common)
            data.selection_start = data.selection_end = data.cursor_pos
        self.completions.open(matches, b.count(b'\n', 0, lineStart))

    def completionKeys(self: Self, io_: Any) -> bool:
        """While the completion list is open: Up / Down (^P / ^N) choose, Enter / Tab accept, Esc / ^G close.
        -> True: this frame's key was the list's."""
        if not self.completions:
            return False
        K = imgui.Key
        ctrl, alt = io_.key_ctrl, io_.key_alt
        lock = imgui.internal.InputFlagsPrivate_.lock_this_frame
        owner = imgui.get_id('##completionKeys')
        if imgui.is_key_pressed(K.escape, False) or (ctrl and imgui.is_key_pressed(K.g, False)):
            self.completions.close()
            return False                                   # (and the keys' usual meaning)
        if alt:
            return False
        nav = ((K.p, -1), (K.n, 1)) if ctrl else ((K.up_arrow, -1), (K.down_arrow, 1))
        for key, step in nav:
            if imgui.is_key_pressed(key):
                imgui.internal.set_key_owner(key, owner, lock)
                self.completions.move(step)
                # An active InputText takes Up / Down back every frame (the lock doesn't hold): the editor
                # moves its cursor a line, and the input line asks for history (ignored while the list is open).
                self.pendingAction = 'keepCursor'
                return True
        if ctrl:
            return False
        if imgui.is_key_pressed(K.tab):
            imgui.internal.set_key_owner(K.tab, owner, lock)  # (not indentation, nor completing again)
            self.pendingAction = 'complete'
            return True
        if imgui.is_key_pressed(K.enter) or imgui.is_key_pressed(K.keypad_enter):
            if self.editorMode:
                # Enter is the field's every frame (it would insert a newline first): the field ignores this
                # frame's keys, and the choice goes in on the next frame (as Alt+Backspace).
                self.readOnlyFrame = True
                self.nextAction = 'complete'
            else:
                self.pendingAction = 'complete'            # (the input line returns Enter: not run, see drawInput)
                self.completionEnter = True
            return True
        return False

    def acceptCompletion(self: Self, data: imgui.InputTextCallbackData, b: bytes, cur: int, lineStart: int) -> int:
        """Enter / Tab in the completion list: its choice replaces the name before the cursor (byte offsets)
        -> the new cursor."""
        token = token_before(b[lineStart:cur].decode('utf-8', errors='ignore'))
        choice = self.completions.choice()
        self.completions.close()
        if not (token and choice):
            return cur
        tb = len(token.encode('utf-8'))
        data.delete_chars(cur - tb, tb)
        data.insert_chars(cur - tb, choice)
        return cur - tb + len(choice.encode('utf-8'))

    def clearOutput(self: Self) -> None:
        self.output = []
        self.outAnchor = self.outEnd = None
        self.dragging = False
        self.outMaxLen = 0

    def applyHistory(self: Self, data: imgui.InputTextCallbackData, direction: int) -> int:
        self.recallHistory(direction)
        text, _ = self.pendingSet
        self.pendingSet = None
        data.delete_chars(0, data.buf_text_len)
        data.insert_chars(0, text)
        cur = len(text.encode('utf-8'))
        data.cursor_pos = cur
        data.selection_start = data.selection_end = cur
        return cur

    def setInput(self: Self, text: str, cursor: Optional[int] = None) -> None:
        # While the field is active imgui ignores the string we pass it, so changes also go
        # through the callback (applied on the next frame).
        self.inputText = text
        self.pendingSet = (text, cursor)

    def recallHistory(self: Self, direction: int) -> None:
        n = len(self.prevCommands)
        if self.historyIdx == n:
            self.historyDraft = self.inputText
        self.historyIdx = (self.historyIdx + direction) % (n + 1)
        self.setInput(self.prevCommands[self.historyIdx][4:] if self.historyIdx < n else self.historyDraft)

    def addOutput(self: Self, kind: str, text: str) -> None:
        for line in text.expandtabs(4).split('\n'):
            self.output.append((kind, line))
            self.outMaxLen = max(self.outMaxLen, len(line))
        if len(self.output) > Max_Output_Lines:
            removed = len(self.output) - Max_Output_Lines
            del self.output[:removed]
            if self.outAnchor is not None and self.outEnd is not None:   # keep the selection on the same text
                (la, ca), (le, ce) = self.outAnchor, self.outEnd
                la, le = la - removed, le - removed
                if max(la, le) < 0:
                    self.outAnchor = self.outEnd = None
                    self.dragging = False
                else:
                    self.outAnchor = (la, ca) if la >= 0 else (0, 0)
                    self.outEnd = (le, ce) if le >= 0 else (0, 0)

    def outSelection(self: Self) -> Tuple[Tuple[int, int], Tuple[int, int]]:
        """The selection's (line, column) start and end, in order; ((0, 0), (-1, 0)) when there is none."""
        if self.outAnchor is None or self.outEnd is None:
            return ((0, 0), (-1, 0))
        return (min(self.outAnchor, self.outEnd), max(self.outAnchor, self.outEnd))

    def outputHasSelection(self: Self) -> bool:
        start, end = self.outSelection()
        return end[0] >= 0 and start != end

    def copySelection(self: Self, codeOnly: bool = False) -> None:
        """Transcript (default): lines verbatim, prompts included -- paste() turns a transcript
        back into code. codeOnly: just the code, for an editor (see code_only())."""
        (lo, c0), (hi, c1) = self.outSelection()
        if hi < 0:
            return
        if codeOnly:   # the whole lines the selection touches
            selected = [(kind, text) for kind, text in self.output[lo:hi + 1] if kind != 'echo']
        else:          # the selected characters
            selected = []
            for i in range(lo, hi + 1):
                kind, text = self.output[i]
                if kind != 'echo':
                    selected.append((kind, text[c0 if i == lo else 0:c1 if i == hi else len(text)]))
        if codeOnly:
            lines = code_only(selected)
            if not lines:
                self.copyNote = (imgui.get_time(), 'No code in the selection: nothing copied')
                return
            paste.putClipboard('\n'.join(lines) + '\n')
            what = f"{len(lines)} line{'s' if len(lines) > 1 else ''} smart copy"
        else:
            lines = [text for _kind, text in selected]
            if not lines:
                return
            paste.putClipboard('\n'.join(lines))
            kind, text = self.output[lo]
            self.lastCopy = None
            if hi > lo and c0 > 0 and kind in ('cmd', 'info') and is_prompt_line(text):
                # Begun part-way into a prompt line: the copy's first line has no prompt, so pasted back it
                # would look like output and be skipped. Remember it as code.
                self.lastCopy = ('\n'.join(lines), text[:4] + text[max(c0, 4):])
            what = f"{len(lines)} line{'s' if len(lines) > 1 else ''}"
        self.copyNote = (imgui.get_time(), f'Copied {what}')

    def pastedLines(self: Self, lines: List[str]) -> List[str]:
        """The clipboard's lines, to paste: when they are our last copy (see copySelection()), its first
        line gets its prompt back, so paste() / editor_paste_text() keep it as code."""
        if self.lastCopy is not None and lines and '\n'.join(line.rstrip('\r') for line in lines) == self.lastCopy[0]:
            return [self.lastCopy[1]] + lines[1:]
        return lines

    # ---- interpreter ----------------------------------------------------------------

    def try_execute(self: Self, s: str) -> None:
        # s is the full line, prompt included: '>>> code' or '... code'
        if s.startswith('>>> /'):
            self.addOutput('cmd', s)
            for i in sorted(x for x in dir(xp) if re.search(s[5:].strip(), x, flags=re.IGNORECASE)):
                self.addOutput('out', i)
            return
        if s.startswith('>>> ?'):
            self.addOutput('cmd', s)
            datarefs = xp.getDataRefsByIndex(count=xp.countDataRefs())
            names = [xp.getDataRefInfo(d).name for d in datarefs]
            for i in sorted(x for x in names if re.search(s[5:].strip(), x, flags=re.IGNORECASE)):
                self.addOutput('out', i)
            return
        if s.startswith('>>> :'):
            self.addOutput('cmd', s)
            self.addOutput('info', '[searching commands]')
            xp_web_api.getCommands(self.asyncQueue, s[5:].strip())
            return

        if s.strip() not in ('>>>', '...'):
            self.addHistory(s)
        self.historyIdx = len(self.prevCommands)
        self.historyDraft = ''
        self.partialCommand.append(s[4:])
        self.addOutput('cmd', s)
        try:
            if codeop.compile_command('\n'.join(self.partialCommand), symbol='single'):
                if s.startswith(CONTINUE) and s != CONTINUE:
                    self.prompt = CONTINUE
                else:
                    if len(self.partialCommand) == 1 and self.partialCommand[0].strip() == '':
                        self.partialCommand = []
                        return
                    self.do('\n'.join(self.partialCommand))
                    self.prompt = PROMPT
                    self.partialCommand = []
            else:
                self.prompt = CONTINUE
        except Exception as e:  # pylint: disable=broad-except
            if isinstance(e, SystemExit):
                raise
            # do it anyway -- this captures the (syntax) exception output and adds it to the window
            try:
                self.do('\n'.join(self.partialCommand))
            except Exception:  # pylint: disable=broad-except
                pass
            # except SystemExit:
            #     # SystemExit doesn't inherit from Exception, so it will not be caught by previous except, anyway
            #     raise
            self.prompt = PROMPT
            self.partialCommand = []

    def do(self: Self, s: str) -> None:
        if s.strip().startswith('#') or s == '':
            return
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(stdout):
            try:
                exec(compile(s, '<string>', 'single'), self.namespace)  # pylint: disable=exec-used
            except Exception:  # pylint: disable=broad-except
                e_type, value, tb = sys.exc_info()
                traceback.print_exception(e_type, value, tb.tb_next if tb else tb)  # skip this frame
        out = stdout.getvalue().rstrip()
        if out:
            self.addOutput('out', out)
        err = stderr.getvalue().rstrip()
        if err:
            self.addOutput('err', err)

    def paste(self: Self, lines: List[str]) -> None:
        lines = [line.rstrip('\r') for line in lines]
        if not lines or lines == ['']:
            return
        # A transcript -- copied from the output pane, or from python documentation, e.g.:
        #    >>> def log(s):
        #    ...   print(f"{s}")
        #    ...
        #    >>> log(42)
        #    42
        # is pasted as just its code: prompts are removed and lines without a prompt (the
        # program's output) are skipped. A '>>> ' line starts a new statement, so it closes
        # any block still open. Anything else is pasted as plain code.
        if any(is_prompt_line(line) for line in lines):
            items = [(line[4:], line.startswith('>>>')) for line in lines if is_prompt_line(line)]
        else:
            items = [(line, False) for line in lines]

        current = self.inputText
        cursor: Optional[int] = None
        for idx, (line, newStatement) in enumerate(items):
            if idx == 0:
                # merge first pasted line with the current input, replacing the selection
                b = current.encode('utf-8')
                ins = line.encode('utf-8')
                current = (b[:self.selStart] + ins + b[self.selEnd:]).decode('utf-8', errors='replace')
                cursor = self.selStart + len(ins)
                continue
            # if there is existing code in the input, execute it first
            if current:
                self.try_execute(self.prompt + current)
                current, cursor = '', None
            if newStatement and self.partialCommand:
                self.try_execute(CONTINUE)   # the transcript left the block: close it
            # A blank line between lines of code shouldn't terminate a block, so if it's not the
            # last line, give it the indentation of the next line.
            # (this will fail if you paste two blank lines in a row within a block... so don't.)
            if line == '' and idx != len(items) - 1:
                next_line = items[idx + 1][0]
                line = ' ' * (len(next_line) - len(next_line.lstrip()))
            if line == '' and not self.partialCommand:
                continue
            self.try_execute(self.prompt + line)
        self.setInput(current, cursor if current else None)
        self.scrollToBottom = True


def modifiers() -> Tuple[bool, bool]:
    """(shift, alt/option) currently held, straight from X-Plane."""
    global _modifiersFailed  # pylint: disable=global-statement
    try:
        flags = xp.getModifierKeys()
        return bool(flags & xp.ShiftFlag), bool(flags & xp.OptionAltFlag)
    except Exception as e:  # pylint: disable=broad-except
        if not _modifiersFailed:     # (once: Shift-click and Option-drag in the output then can't work)
            _modifiersFailed = True
            xp.log(f"{TAG} xp.getModifierKeys() failed, so Shift-click / {ALT_NAME}-drag in the output "
                   f"are unavailable: {type(e).__name__}: {e}")
        return False, False


_modifiersFailed = False


def code_only(selected: List[Tuple[str, str]]) -> List[str]:
    """The code in a run of output lines, for an editor: prompt lines with the prompt removed;
    output (results, prints, tracebacks) and /, ?, : searches dropped; the empty '...' that
    closes a block becomes a blank line. Runs of blank lines collapse to one."""
    lines: List[str] = []
    for kind, text in selected:
        if kind not in ('cmd', 'info') or not is_prompt_line(text):
            continue
        if re.match(r'>>> [/?:]', text):
            continue
        code = text[4:].rstrip()
        if code == '' and (not lines or lines[-1] == ''):
            continue
        lines.append(code)
    while lines and lines[-1] == '':
        lines.pop()
    return lines


def editor_paste_text(lines: List[str]) -> str:
    """^V into the editor: the clipboard as code -- a transcript loses its prompts and output."""
    lines = [line.rstrip('\r') for line in lines]
    if any(is_prompt_line(line) for line in lines):
        lines = [line[4:] for line in lines if is_prompt_line(line)]
    return '\n'.join(lines).expandtabs(4)


def is_prompt_line(line: str) -> bool:
    return line.startswith((PROMPT, CONTINUE)) or line in ('>>>', '...')


def style_pad_x() -> float:
    return imgui.get_style().frame_padding.x
