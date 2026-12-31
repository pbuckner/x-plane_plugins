"""Windows with a message: MessageWindow, and DownloadWindow, whose message tells how far a download is
(zip_download's: samples, updates). To see one without X-Plane:

    tools/standalone.py updater/message.py:DownloadWindow --binding pyimgui --gl --size 640x320 \\
        --font "<X-Plane>/Resources/fonts/Roboto-Regular.ttf"
"""
import time
from typing import Self, Any, Callable, Optional
from XPPython3 import xp
from XPPython3.updater.styled_window import GREEN, HEADER, MARGIN, RED, StyledWindow, WHITE, YELLOW

_windows: list['MessageWindow'] = []                     # open, or hidden while a download still runs

LINE = 21
# Not in pyimgui's fonts, which have only Latin-1
REPLACE = str.maketrans({'\u2022': '\xb7', '\u25e6': '-', '\u2013': '-', '\u2014': '-', '\u2018': "'", '\u2019': "'",
                         '\u201c': '"', '\u201d': '"', '\u2026': '...'})


class MessageWindow(StyledWindow):
    WIDTH = 640
    TEXT_TOP = HEADER + 18

    def __init__(self: Self, title: str = "XPPython3", heading: str = "XPPython3", subheading: str = "",
                 text: str = "", lines: int = 0, button: Optional[tuple[str, Callable[[], Any]]] = None) -> None:
        """lines: make room for so many, if there will be more than text has. button: (label, what it does), beside
        Close; it closes the window too."""
        super().__init__()
        self.TITLE, self.HEADING, self.SUBHEADING = title, heading, subheading   # pylint: disable=invalid-name
        self.text = text
        self.button = button
        self.HEIGHT = self.TEXT_TOP + LINE * max(2, lines, len(text.split('\n'))) + 70   # pylint: disable=invalid-name

    def open(self: Self) -> None:
        try:
            self.createWindow()
        except Exception:
            self.cleanup()
            raise
        _windows.append(self)
        self.win.setOnClose(lambda _win: self.close())
        self.place()

    def place(self: Self) -> None:
        self.center()

    def isOpen(self: Self) -> bool:
        return self.win is not None and self.win.isVisible()

    def close(self: Self) -> None:
        """(Not while it is being drawn: see dismiss().)"""
        if self in _windows:
            _windows.remove(self)
        self.cleanup()

    def dismiss(self: Self) -> None:
        """As the close box does: setOnClose()'s callback, close(), is called from a flight loop."""
        xp.setWindowIsVisible(self.win.windowID, 0)

    # ---- drawing -----------------------------------------------------------------

    def content(self: Self, imgui: Any, width: float) -> None:
        height, gap = 30, 8
        y = imgui.get_window_height() - MARGIN - height
        # (in a region of its own: it scrolls, if a line turns out longer than expected)
        imgui.set_cursor_pos((MARGIN, self.TEXT_TOP))
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, LINE - imgui.get_text_line_height()))
        imgui.begin_child("text", width - 2 * MARGIN, y - 10 - self.TEXT_TOP)
        imgui.push_style_color(imgui.COLOR_TEXT, *self.textColor())
        imgui.push_text_wrap_pos(0.0)
        for line in self.text.translate(REPLACE).split('\n'):
            imgui.text_unformatted(line)
        imgui.pop_text_wrap_pos()
        imgui.pop_style_color()
        imgui.end_child()
        imgui.pop_style_var()

        x = width - MARGIN - 90
        imgui.set_cursor_pos((x, y))
        if imgui.button(f"{self.closeLabel()}###close", 90, height):
            self.dismiss()
        if self.button is not None:
            label, action = self.button
            button_width = imgui.calc_text_size(label)[0] + 32
            imgui.set_cursor_pos((x - gap - button_width, y))
            if imgui.button(label, button_width, height):
                self.dismiss()
                action()

    def textColor(self: Self) -> tuple:
        return WHITE

    def closeLabel(self: Self) -> str:
        return "Close"


class DownloadWindow(MessageWindow):
    """As XPProgressWindow: setCaption() and setProgress(); and finished()."""
    TEXT_TOP = HEADER + 38

    def __init__(self: Self, heading: str = "Download", subheading: str = "", lines: int = 2) -> None:
        super().__init__(heading, heading, subheading, lines=lines)
        self.progress = 0.0
        self.succeeded: Optional[bool] = None            # None: it still runs
        self.closed = False
        self.started = time.monotonic()

    def place(self: Self) -> None:
        # At the top right: the first time XPPython3 runs, PIP Output is at the top left, Preferences in the middle
        _left, top, right, _bottom = self.monitor()
        right, top = right - 50, top - 100
        xp.setWindowGeometry(self.win.windowID, right - self.WIDTH, top, right, top - self.HEIGHT)

    def show(self: Self) -> None:
        xp.bringWindowToFront(self.win.windowID)

    def setCaption(self: Self, caption: str = '') -> None:
        self.text = caption

    def setProgress(self: Self, value: float = 0) -> None:
        self.progress = min(max(value, 0.0), 1.0)

    def finished(self: Self, succeeded: bool) -> None:
        self.succeeded = succeeded
        if self.closed:
            self.close()

    def close(self: Self) -> None:
        """Hidden, until the download has ended."""
        self.closed = True
        if self.succeeded is None:
            self.win.setVisible(False)
        else:
            super().close()

    def content(self: Self, imgui: Any, width: float) -> None:
        if self.succeeded is None:
            # (its size may not be known: then only that it is running)
            self.progressBar(imgui, HEADER + 20, YELLOW + (1.0, ), self.progress or None, self.started)
        else:
            self.progressBar(imgui, HEADER + 20, GREEN if self.succeeded else RED, 1.0)
        super().content(imgui, width)

    def textColor(self: Self) -> tuple:
        return RED if self.succeeded is False else WHITE

    def closeLabel(self: Self) -> str:
        return "Hide" if self.succeeded is None else "Close"


def cleanup() -> None:
    """XPPython3 is stopping: whatever is still open."""
    while _windows:
        _windows.pop().cleanup()
