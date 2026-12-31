"""The Preferences window, and the preferences file. To see it without X-Plane (it reads, and Save writes, that
X-Plane's preferences):

    tools/standalone.py updater/preferences.py:Preferences --binding pyimgui --gl --size 640x510 \\
        --font "<X-Plane>/Resources/fonts/Roboto-Regular.ttf"
"""
from typing import Self, Any
import uuid
import webbrowser
import os
import configparser
from XPPython3 import xp
from XPPython3.updater.styled_window import HEADER, MARGIN, StyledWindow
from XPPython3.xp_typing import XPLMCommandRef, XPLMCommandPhase

DOCUMENTATION = 'https://xppython3.rtfd.io/en/latest/usage/preferences.html'


class Preferences(StyledWindow):
    TITLE = "XPPython3 Preferences"
    HEADING = "Preferences"
    SUBHEADING = "Enable/Disable common preferences and click 'Save' when complete."
    WIDTH, HEIGHT = 640, 510

    def __init__(self: Self) -> None:
        super().__init__()
        self.preferences: dict = {}
        self.popup_preferences_dialog = False
        self.config_ini = self.load_config()
        self.temp_preferences: dict = self.preferences.copy()   # as edited in the window, until Save

    def save_config(self: Self, preferences: dict) -> None:
        ini_file = os.path.join(xp.getSystemPath(), 'Output', 'preferences', 'xppython3.ini')
        parser = configparser.ConfigParser()
        parser.read(ini_file)
        if not parser.has_section('Main'):
            parser.add_section('Main')
        parser['Main'].update(preferences)
        try:
            with open(ini_file, 'w', encoding='UTF-8') as configfile:
                parser.write(configfile)
        except PermissionError:
            xp.log(f"Failed to write preferences to {ini_file}. Permission error")

    def load_config(self: Self) -> configparser.ConfigParser:
        # returns configuration as read from .ini file...
        # Which_may_be empty (will not return any error notification)
        ini_file = os.path.join(xp.getSystemPath(), 'Output', 'preferences', 'xppython3.ini')
        parser = configparser.ConfigParser()
        parser.read(ini_file)
        if parser.get(section='Main', option='uuid', fallback='') == '':
            self.popup_preferences_dialog = True
            if not parser.has_section('Main'):
                parser.add_section('Main')
            parser['Main'].update({'uuid': str(uuid.uuid4())})
            self.save_config(dict(parser['Main']))
            parser.read(ini_file)

        self.preferences = {'check_for_update': True,
                            'collect_xppython3_stats': True,
                            'collect_python_plugin_stats': True,
                            'debug': False,
                            'flush_log': False,
                            'log_file_preserve': False,
                            'log_file_name': 'XPPython3Log.txt',
                            'py_verbose': False,
                            'uuid': '',
                            }
        for pref, value in list(self.preferences.items()):
            if isinstance(value, bool):
                self.preferences[pref] = parser['Main'].getboolean(pref, fallback=value)
            elif isinstance(value, float):
                self.preferences[pref] = parser['Main'].getfloat(pref, fallback=value)
            elif isinstance(value, int):
                self.preferences[pref] = parser['Main'].getint(pref, fallback=value)
            else:
                self.preferences[pref] = parser['Main'].get(pref, fallback=value)

        return parser

    def toggleCommand(self: Self, _inCommand: XPLMCommandRef, inPhase: XPLMCommandPhase, _refCon: Any) -> int:
        if inPhase == xp.CommandBegin:
            if self.win is None or not self.win.isVisible():
                # Opened: what is in the file, not what was left by Cancel (or the close box, which is the same)
                self.load_config()
                self.temp_preferences = self.preferences.copy()
                if self.win is None:
                    self.createWindow()
                    self.center()
                else:
                    self.win.setVisible(True)
            xp.bringWindowToFront(self.win.windowID)
        return 0

    def save(self: Self) -> None:
        self.preferences = self.temp_preferences.copy()
        self.save_config({key: str(value) for key, value in self.preferences.items()})

    def option(self: Self, imgui: Any, name: str, label: str) -> None:
        """A preference's checkbox."""
        imgui.set_cursor_pos_x(2 * MARGIN)
        _changed, self.temp_preferences[name] = self.checkbox(imgui, label, bool(self.temp_preferences[name]))

    def content(self: Self, imgui: Any, width: float) -> None:
        def text(s: str) -> None:
            imgui.set_cursor_pos_x(MARGIN)
            imgui.push_text_wrap_pos(width - MARGIN)
            imgui.text_wrapped(s)
            imgui.pop_text_wrap_pos()

        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (4, 3))    # (smaller boxes than About's: there are more)
        imgui.set_cursor_pos_y(HEADER + 16)
        text("We'd like your permission to do the following, anonymously:")
        self.option(imgui, 'check_for_update', "Check for updates to XPPython3")
        self.option(imgui, 'collect_xppython3_stats', "Collect XPPython3 usage statistics")
        self.option(imgui, 'collect_python_plugin_stats', "Collect Python Plugins usage statistics")
        imgui.dummy(0, 2)
        text("XPPython3 is free and does not require Internet access to use.\n"
             "For details on what we may collect, why, and what your options are, see:")
        imgui.pop_style_var()
        imgui.set_cursor_pos_x(2 * MARGIN)
        if imgui.button("Documentation"):
            webbrowser.open(DOCUMENTATION)

        y = imgui.get_cursor_pos_y() + 4
        self.separator(imgui, y)
        imgui.set_cursor_pos_y(y + 12)
        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (4, 3))
        text("If you are debugging python plugins, you might find these options useful "
             "(there is a slight performance impact):")
        self.option(imgui, 'debug', "Enable debug mode (verbose python logging & disable usage collection)")
        self.option(imgui, 'flush_log', "Enable log flush on write")
        imgui.pop_style_var()

        button_width, button_height, gap = 90, 30, 8
        y = imgui.get_window_height() - MARGIN - button_height
        self.separator(imgui, y - 14)
        imgui.set_cursor_pos((MARGIN, y - 1))
        imgui.push_text_wrap_pos(width - MARGIN - 2 * button_width - 3 * gap)
        imgui.text_wrapped("You can update by selecting the XPPython3 -> Preferences menu.")
        imgui.pop_text_wrap_pos()
        imgui.set_cursor_pos((width - MARGIN - 2 * button_width - gap, y))
        if imgui.button("Save", button_width, button_height):
            self.save()
            self.win.setVisible(False)
        imgui.set_cursor_pos((width - MARGIN - button_width, y))
        if imgui.button("Cancel", button_width, button_height):
            self.win.setVisible(False)
