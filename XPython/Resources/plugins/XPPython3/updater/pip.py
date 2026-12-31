"""The PIP Package Installer window. To see it without X-Plane (Install does install, in that X-Plane's python):

    tools/standalone.py updater/pip.py:Pip --binding pyimgui --gl --size 600x290 \\
        --font "<X-Plane>/Resources/fonts/Roboto-Regular.ttf"
"""
import re
import time
import webbrowser
from typing import Self, Any, Callable, Optional
from XPPython3 import xp
from XPPython3.updater.packages import Package, Packages
from XPPython3.updater.styled_window import AMBER, GRAY, GREEN, HEADER, MARGIN, RED, StyledWindow, WHITE
from XPPython3.utils import xp_pip
from XPPython3.xp_typing import XPLMCommandRef, XPLMCommandPhase

LOGGED = "This information has been added to XPPython3 log file."
CONFIRM_SECONDS = 8                                      # "Really remove?" is Remove again after this
USERS = 6                                                # how many of the plugins using a package are named
LIST_HEIGHT = 270                                        # how much higher the window is with the packages shown


class Pip(StyledWindow):
    TITLE = "PIP Package Installer"
    HEADING = "PIP Package Installer"
    SUBHEADING = "Enter one or more python packages below, then press 'Install'."
    WIDTH, HEIGHT = 600, 290

    def __init__(self: Self) -> None:
        super().__init__()
        self.packages = ''                               # as typed
        self.status = ''
        self.status_color = GREEN
        self.focus = True                                # put the cursor in the field, in the next frame
        self.busy = False                                # pip is installing or removing, for this window
        self.managing = False                            # the installed packages are shown
        self.installed = Packages()
        self.filter = ''
        self.confirm = ('', 0.0)                         # the package Remove was pressed for, and until when
        self.details = ''                                # the package whose details are shown

    def toggleCommand(self: Self, _inCommand: XPLMCommandRef, inPhase: XPLMCommandPhase, _refCon: Any) -> int:
        if inPhase == xp.CommandBegin:
            if self.win is not None and self.win.isVisible() and self.win.isFrontmost():
                self.win.setVisible(False)
                self.releaseKeyboard()
                return 0
            if self.win is None:
                self.createWindow()
                self.win.setOnClose(lambda _win: self.releaseKeyboard())
            else:
                self.win.setVisible(True)
            xp.bringWindowToFront(self.win.windowID)
            self.focus = True
            self.installed.refresh()
        return 0

    def cleanup(self: Self) -> None:
        self.installed.stop()
        super().cleanup()

    def releaseKeyboard(self: Self) -> None:
        """Hidden while typing in it: the keyboard goes back to X-Plane."""
        if self.win.hasInputFocus():
            self.win.requestInputFocus(False)
            # Given, not taken by something else (see ImguiHost.drawFrame()): it may be asked for on reopening
            self.win._hadFocus = False                   # pylint: disable=protected-access

    # ---- pip ---------------------------------------------------------------------

    def run(self: Self, action: Callable, packages: list[str], doing: str) -> bool:
        """action: xp_pip.load_packages or remove_packages. One at a time: two would change the same files."""
        if self.busy:
            self.status, self.status_color = "Wait for pip to finish: it is still working.", AMBER
            return False
        self.busy = True
        self.status, self.status_color = f"{doing}: {' '.join(packages)}", GREEN
        try:
            action(packages, end_message=LOGGED, on_done=self.finished)
        except Exception:
            self.busy = False
            raise
        return True

    def finished(self: Self, returncode: Optional[int]) -> None:
        self.busy = False
        if returncode != 0:
            self.status, self.status_color = "Failed: see the PIP Output window.", RED
        else:
            self.status, self.status_color = "Completed.", GREEN
        self.installed.refresh()

    def install(self: Self) -> None:
        packages = [x for x in re.split('[, ]+', self.packages) if x]
        xp.log(f"Looking to install packages: {packages}")
        if not packages or self.run(xp_pip.load_packages, packages, "Looking to install packages"):
            self.packages = ''

    # ---- drawing -----------------------------------------------------------------

    def content(self: Self, imgui: Any, width: float) -> None:
        self.installed.poll()
        button_width, gap = 90, 8
        y = HEADER + 20
        if self.focus:
            self.focus = False
            imgui.set_keyboard_focus_here()
        imgui.set_cursor_pos((MARGIN, y))
        imgui.push_item_width(width - 2 * MARGIN - button_width - gap)
        entered, self.packages = imgui.input_text("##packages", self.packages, 1024,
                                                  imgui.INPUT_TEXT_ENTER_RETURNS_TRUE)
        imgui.pop_item_width()
        imgui.set_cursor_pos((width - MARGIN - button_width, y))
        pressed = imgui.button("Install", button_width, imgui.get_frame_height())
        if entered or pressed:
            self.install()

        imgui.set_cursor_pos((MARGIN, y + 42))
        imgui.text_colored("Common packages: requests, pyopengl, cryptography, urllib3, six", *GRAY)
        imgui.set_cursor_pos((MARGIN, y + 62))
        imgui.text_colored("Installing a package you already have upgrades it.", *GRAY)
        imgui.set_cursor_pos((MARGIN, y + 90))
        if self.installed.restart and not self.busy and self.status_color == GREEN:
            imgui.text_colored(f"{self.status} Restart X-Plane to use the change.".strip(), *AMBER)
        elif self.status:
            imgui.text_colored(self.shorten(imgui, self.status, width - 2 * MARGIN), *self.status_color)

        self.separator(imgui, y + 120)
        imgui.set_cursor_pos((MARGIN - 6, y + 130))
        managing = bool(imgui.tree_node("Manage installed packages", imgui.TREE_NODE_NO_TREE_PUSH_ON_OPEN))
        if managing != self.managing:
            self.managing = managing
            self.setHeight()
        if managing:
            self.manage(imgui, width, y + 166)

    def setHeight(self: Self) -> None:
        """Higher or lower, for the list of packages: its top stays, unless there is no room below."""
        window = self.win.windowID
        height = self.HEIGHT + (LIST_HEIGHT if self.managing else 0)
        # (with the list, it can be made higher, for a longer one)
        xp.setWindowResizingLimits(window, self.WIDTH, height, self.WIDTH, 10000 if self.managing else height)
        left, top, _right, _bottom = xp.getWindowGeometry(window)
        top = max(top, self.monitor()[3] + height + 20)
        xp.setWindowGeometry(window, left, top, left + self.WIDTH, top - height)

    def manage(self: Self, imgui: Any, width: float, y: float) -> None:
        """The installed packages, below y."""
        check_width, gap = 160, 8
        imgui.set_cursor_pos((MARGIN, y))
        imgui.push_item_width(width - 2 * MARGIN - check_width - gap)
        _changed, self.filter = imgui.input_text_with_hint("##filter", "Filter", self.filter, 64)
        imgui.pop_item_width()
        imgui.set_cursor_pos((width - MARGIN - check_width, y))
        checking = self.installed.checking
        if imgui.button("Checking..." if checking else "Check for updates", check_width, imgui.get_frame_height()):
            self.installed.check()                       # (nothing, while it is checking)

        bottom = imgui.get_window_height() - 40
        imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, 0.0, 0.0, 0.0, 0.25)
        imgui.set_cursor_pos((MARGIN, y + 40))
        imgui.begin_child("packages", width - 2 * MARGIN, bottom - y - 40, border=True)
        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (8, 2))
        shown = [p for p in self.installed.installed or [] if self.filter.strip().lower() in p.name.lower()]
        y = 8.0
        for package in shown:
            y = self.row(imgui, package, y)
        if not shown:
            imgui.text_colored("Looking..." if self.installed.installed is None and not self.installed.error
                               else "None", *GRAY)
        imgui.pop_style_var()
        imgui.end_child()
        imgui.pop_style_color()

        imgui.set_cursor_pos((MARGIN, bottom + 12))
        upgrades = sum(self.installed.newest(p) is not None for p in self.installed.installed or [])
        if self.installed.error:
            imgui.text_colored(self.installed.error, *RED)
        elif checking:
            imgui.text_colored("Asking pypi.org for newer versions...", *GRAY)
        elif self.installed.checked:
            imgui.text_colored(f"{upgrades} can be upgraded." if upgrades else "All are up to date.",
                               *(AMBER if upgrades else GREEN))

    def row(self: Self, imgui: Any, package: Package, y: float) -> float:
        """One package: its name (which shows its details), version, what there is to say of it, and its buttons.
        Returns where the next one goes."""
        name, version, note = 8, 190, 285
        right = imgui.get_window_width() - 22            # (the scrollbar)
        imgui.push_id(package.name)
        imgui.set_cursor_pos((name, y + 2))
        opened = self.details == package.name
        imgui.push_style_color(imgui.COLOR_HEADER, 1.0, 1.0, 1.0, 0.10)
        imgui.push_style_color(imgui.COLOR_HEADER_HOVERED, 1.0, 1.0, 1.0, 0.16)
        imgui.push_style_color(imgui.COLOR_HEADER_ACTIVE, 1.0, 1.0, 1.0, 0.22)
        clicked, _selected = imgui.selectable(self.shorten(imgui, package.name, version - name - 8), opened,
                                              width=version - name - 6)
        imgui.pop_style_color(3)
        if clicked:
            self.details = '' if opened else package.name
        imgui.set_cursor_pos((version, y + 2))
        imgui.text_colored(self.shorten(imgui, package.version, note - version - 8), *GRAY)

        confirming = self.confirming(package)
        newest = self.installed.newest(package)
        text, color = "", GRAY
        if package.own:
            text = "used by XPPython3"
        else:
            right -= self.removeButton(imgui, package, right, y, "Remove")
            if confirming:
                text = package.warning()
                color = RED if package.used_by or package.needed_by else AMBER
            elif newest:
                right -= imgui.calc_text_size("Upgrade")[0] + 16 + 6
                imgui.set_cursor_pos((right, y))
                if imgui.button("Upgrade"):
                    self.run(xp_pip.load_packages, [package.name], "Upgrading")
                text, color = f"{newest} available", AMBER
        imgui.set_cursor_pos((note, y + 2))
        imgui.text_colored(self.shorten(imgui, text, right - note - 8), *color)
        if text and imgui.is_item_hovered() and imgui.calc_text_size(text)[0] > right - note - 8:
            imgui.set_tooltip(text)
        y += 27
        if opened:
            y = self.drawDetails(imgui, package, y)
        imgui.pop_id()
        return y

    def confirming(self: Self, package: Package) -> bool:
        return self.confirm[0] == package.name and time.monotonic() < self.confirm[1]

    def removeButton(self: Self, imgui: Any, package: Package, right: float, y: float, label: str) -> float:
        """Its right edge at right; pressed once, it asks. Returns its width."""
        confirming = self.confirming(package)
        label = "Really remove?" if confirming else label
        width = imgui.calc_text_size(label)[0] + 16
        imgui.set_cursor_pos((right - width, y))
        if confirming:
            imgui.push_style_color(imgui.COLOR_BUTTON, 0.70, 0.20, 0.18, 1.0)
            imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, 0.82, 0.27, 0.24, 1.0)
        pressed = imgui.button(f"{label}###remove")
        if confirming:
            imgui.pop_style_color(2)
        if pressed and confirming:
            self.confirm = ('', 0.0)
            self.run(xp_pip.remove_packages, [package.name], "Removing")
        elif pressed:
            self.confirm = (package.name, time.monotonic() + CONFIRM_SECONDS)
        return width

    def drawDetails(self: Self, imgui: Any, package: Package, y: float) -> float:
        """Below its row: what it is for, when and how it came here, and what uses it."""
        left, right = 24, imgui.get_window_width() - 22

        def line(text: str, color: tuple = GRAY) -> None:
            nonlocal y
            imgui.set_cursor_pos((left, y))
            imgui.push_text_wrap_pos(right)
            imgui.push_style_color(imgui.COLOR_TEXT, *color)
            imgui.text_wrapped(text)
            imgui.pop_style_color()
            imgui.pop_text_wrap_pos()
            y += imgui.get_item_rect_size()[1] + 3

        if package.summary:
            line(package.summary, WHITE)
        if package.installed():
            line(package.installed())
        line(package.origin())
        if package.needed_by:
            line(f"Needed by: {', '.join(package.needed_by)}")
        if package.used_by:
            more = len(package.used_by) - USERS
            line(f"Used by: {', '.join(package.used_by[:USERS])}{f' and {more} more' if more > 0 else ''}")
        elif not package.own:
            line("No plugin was found using it.")

        y += 3
        buttons = False
        if package.home.startswith(('https://', 'http://')):
            buttons = True
            imgui.set_cursor_pos((left, y))
            if imgui.button("Home page"):
                webbrowser.open(package.home)
        if package.own and not package.vital:
            buttons = True
            width = self.removeButton(imgui, package, right, y, "Remove anyway...")
            if self.confirming(package):
                text = self.shorten(imgui, package.warning(), right - width - left - 100)
                imgui.set_cursor_pos((right - width - 8 - imgui.calc_text_size(text)[0], y + 2))
                imgui.text_colored(text, *RED)
        return y + (33 if buttons else 6)
