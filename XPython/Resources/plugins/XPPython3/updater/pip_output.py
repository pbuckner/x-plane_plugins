"""The PIP Output window: what pip is doing, for utils.xp_pip -- which any plugin may call, and which installs
XPPython3's own packages the first time. To see it without X-Plane:

    tools/standalone.py updater/pip_output.py:PipOutput --binding pyimgui --gl --size 640x360 --font-size 14 \\
        --font "<X-Plane>/Resources/fonts/Roboto-Regular.ttf"
"""
import time
from typing import Self, Any, Optional
from XPPython3 import xp
from XPPython3.updater.styled_window import AMBER, GRAY, GREEN, MARGIN, RED, StyledWindow, YELLOW

_windows: list['PipOutput'] = []                         # open, or hidden while pip still runs


class PipOutput(StyledWindow):
    TITLE = "PIP Output"
    BAND = False
    FONT_SIZE = 14
    WIDTH, HEIGHT = 640, 360

    def __init__(self: Self) -> None:
        super().__init__()
        self.lines: list[str] = []
        self.started = time.monotonic()
        self.elapsed = 0                                 # seconds
        self.returncode: Optional[int] = None
        self.running = True
        self.closed = False                              # by the user

    def open(self: Self) -> None:
        try:
            self.createWindow()
        except Exception:
            self.cleanup()                               # (xp_pip uses another window)
            raise
        _windows.append(self)
        xp.setWindowResizingLimits(self.win.windowID, 400, 240, 10000, 10000)
        # At the top left: XPPython3's other windows open at the bottom left, or in the middle
        left, top, _right, _bottom = self.monitor()
        left, top = left + 50, top - 100
        xp.setWindowGeometry(self.win.windowID, left, top, left + self.WIDTH, top - self.HEIGHT)
        self.win.setOnClose(lambda _win: self.close())

    # ---- xp_pip's ------------------------------------------------------------------

    def add(self: Self, line: str) -> None:
        self.lines.append(line)

    def get_data(self: Self) -> list[str]:
        return list(self.lines)

    def finished(self: Self, returncode: Optional[int]) -> None:
        """pip has ended: 0 if it did what it was asked to, None if it could not be run."""
        self.elapsed = int(time.monotonic() - self.started)
        self.returncode = returncode
        self.running = False
        if self.closed:
            self.close()

    def close(self: Self) -> None:
        """Hide it, and delete it once pip has ended: until then there may be more lines to add (and to log)."""
        self.closed = True
        if self.running:
            self.win.setVisible(False)
            return
        if self in _windows:
            _windows.remove(self)
        self.cleanup()

    # ---- drawing ---------------------------------------------------------------

    def content(self: Self, imgui: Any, width: float) -> None:
        if self.running:
            self.elapsed = int(time.monotonic() - self.started)
            message, color = "Running pip...", YELLOW + (1.0, )
        elif self.returncode == 0:
            message, color = "Completed", GREEN
        else:
            message, color = "Failed: see the messages below", RED
        imgui.set_cursor_pos((MARGIN, 12))
        imgui.text_colored(message, *color)
        seconds = f"{self.elapsed // 60}:{self.elapsed % 60:02}"
        imgui.set_cursor_pos((width - MARGIN - imgui.calc_text_size(seconds)[0], 12))
        imgui.text_colored(seconds, *GRAY)

        # A bar: pip does not say how far it is, so only that it is running
        self.progressBar(imgui, 36, color, None if self.running else 1.0, self.started)

        button_width, button_height, gap = 90, 28, 8
        y = imgui.get_window_height() - 12 - button_height
        imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, 0.0, 0.0, 0.0, 0.25)
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, 3))
        imgui.set_cursor_pos((MARGIN, 50))
        imgui.begin_child("lines", width - 2 * MARGIN, y - 12 - 50, border=True)
        at_end = imgui.get_scroll_y() >= imgui.get_scroll_max_y()
        imgui.push_text_wrap_pos(0.0)
        for line in self.lines:
            start = line.lstrip().upper()
            if start.startswith('ERROR'):
                imgui.push_style_color(imgui.COLOR_TEXT, *RED)
            elif start.startswith(('WARNING', 'DEPRECATION')):
                imgui.push_style_color(imgui.COLOR_TEXT, *AMBER)
            elif start.startswith('$ '):
                imgui.push_style_color(imgui.COLOR_TEXT, *GRAY)
            else:
                imgui.text_unformatted(line)
                continue
            imgui.text_unformatted(line)
            imgui.pop_style_color()
        imgui.pop_text_wrap_pos()
        if at_end:                                       # follow the newest line, unless scrolled back
            imgui.set_scroll_here_y(1.0)
        imgui.end_child()
        imgui.pop_style_var()
        imgui.pop_style_color()

        imgui.set_cursor_pos((width - MARGIN - 2 * button_width - gap, y))
        if imgui.button("Copy", button_width, button_height):
            imgui.set_clipboard_text('\n'.join(self.lines))
        imgui.set_cursor_pos((width - MARGIN - button_width, y))
        if imgui.button("Close", button_width, button_height):
            # As the close box does: setOnClose()'s callback is called, from a flight loop. (Not close() here: the
            # window is being drawn. Nor setVisible(), which would not count as closing it.)
            xp.setWindowIsVisible(self.win.windowID, 0)


def cleanup() -> None:
    """XPPython3 is stopping: whatever is still open."""
    while _windows:
        _windows.pop().cleanup()
