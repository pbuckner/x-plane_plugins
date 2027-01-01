"""The About window. To see it without X-Plane:

    tools/standalone.py updater/about.py:About --binding pyimgui --gl --size 600x342 \\
        --font "<X-Plane>/Resources/fonts/Roboto-Regular.ttf"
"""
import os
import re
import webbrowser
from typing import Self, Any, Optional, Callable
from XPPython3 import xp
from XPPython3.updater.currency import Currency
from XPPython3.updater.styled_window import AMBER, GRAY, GREEN, HEADER, MARGIN, StyledWindow
from XPPython3.xp_typing import XPLMCommandRef, XPLMCommandPhase

LINKS = (('User Documentation', 'https://xppython3.rtfd.io/en/latest/usage/installation_plugin.html'),
         ('Plugin Development', 'https://xppython3.rtfd.io/en/latest/development/index.html'),
         ('Support', 'https://forums.x-plane.org/index.php?/forums/topic/225976-xppython3-now-available/'),
         ('Donate', 'https://www.paypal.com/cgi-bin/webscr?cmd=_s-xclick&hosted_button_id=TA3EJ9VWFCH3N&source=url'),
         ('Changelog', 'https://xppython3.rtfd.io/en/latest/changelog.html'))


LICENSES = 'https://xppython3.rtfd.io/en/latest/THIRD-PARTY-LICENSES.html'
LINK = (0.45, 0.72, 0.98, 1.0)


def license_line() -> str:
    """The copyright, from the LICENSE.txt which comes with XPPython3 (not there when run from its repository)."""
    try:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'LICENSE.txt')
        with open(path, encoding='utf-8') as f:
            found = re.search(r'^Copyright \(c\) (.+)$', f.read(), re.MULTILINE)
    except (OSError, ValueError):
        found = None
    return f"\xa9 {found[1].strip()}. MIT License" if found else "MIT License"


class About(StyledWindow):
    TITLE = "About XPPython3"
    SUBHEADING = "X-Plane Plugin to support Python3 plugins"
    HEIGHT = 342

    def __init__(self: Self) -> None:
        super().__init__()
        self.config: dict = {}
        self.new_version = '0.0'
        self.beta_version = '0.0'
        self.setUpdateMenu: Optional[Callable] = None
        self.Version = '0.0'
        self.license = license_line()

    def toggleCommand(self, _inCommand: XPLMCommandRef, inPhase: XPLMCommandPhase, _refCon: Any) -> int:
        if inPhase == xp.CommandBegin:
            if self.win is None:
                self.createWindow()
            elif self.win.isVisible() and self.win.isFrontmost():
                self.win.setVisible(False)
            else:
                self.win.setVisible(True)
                xp.bringWindowToFront(self.win.windowID)
        return 0

    def content(self: Self, imgui: Any, width: float) -> None:
        # The version, and whether it is current
        y = HEADER + 16
        imgui.set_cursor_pos((MARGIN, y + 6))
        imgui.text(f"This is Version {xp.VERSION}")
        label = "Include Betas"
        box = imgui.get_frame_height() + 4 + imgui.calc_text_size(label)[0]
        imgui.set_cursor_pos((width - MARGIN - box, y))
        changed, beta = self.checkbox(imgui, label, bool(self.config.get('beta', False)))
        if changed:
            self.config['beta'] = beta
            if self.setUpdateMenu is not None:
                self.setUpdateMenu()
        currency = Currency(self.Version, self.beta_version,
                            self.new_version).get_currency(self.config.get('beta', False))
        color = GREEN if 'up-to-date' in currency else AMBER if 'available' in currency else GRAY
        imgui.set_cursor_pos((MARGIN, y + 34))
        imgui.text_colored(currency, *color)

        y += 64
        self.separator(imgui, y)
        imgui.set_cursor_pos((MARGIN, y + 12))
        imgui.push_text_wrap_pos(width - MARGIN)
        imgui.text_wrapped("Based off of Sandy Barbour's Python2 plugin, this plugin is updated for X-Plane 11.50+, "
                           "and python3 language.")
        imgui.set_cursor_pos_x(MARGIN)
        imgui.text("See documentation at xppython3.rtfd.io.")
        imgui.pop_text_wrap_pos()

        # The links: a row of buttons across the window, the spare width shared among them
        gap = 8
        widths = [imgui.calc_text_size(text)[0] for text, _url in LINKS]
        spare = (width - 2 * MARGIN - gap * (len(LINKS) - 1) - sum(widths)) / len(LINKS)
        x, y = MARGIN, imgui.get_window_height() - MARGIN - 30 - 26
        for (text, url), w in zip(LINKS, widths):
            imgui.set_cursor_pos((x, y))
            if imgui.button(text, w + spare, 30):
                webbrowser.open(url)
            x += w + spare + gap

        # The license, and a link to the others'
        y = imgui.get_window_height() - 34
        imgui.set_cursor_pos((MARGIN, y))
        imgui.text_colored(self.license, *GRAY)
        label = "Licenses"
        imgui.set_cursor_pos((width - MARGIN - imgui.calc_text_size(label)[0], y))
        imgui.text_colored(label, *LINK)
        if imgui.is_item_hovered():
            imgui.set_mouse_cursor(imgui.MOUSE_CURSOR_HAND)
            x1, (x2, y2) = imgui.get_item_rect_min()[0], imgui.get_item_rect_max()
            imgui.get_window_draw_list().add_line(x1, y2, x2, y2, imgui.get_color_u32_rgba(*LINK))
            if imgui.is_mouse_clicked(0):
                webbrowser.open(LICENSES)
