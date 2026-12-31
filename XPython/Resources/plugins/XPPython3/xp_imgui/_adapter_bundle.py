#####################################
# YOU SHOULD NOT NEED TO MODIFY THIS FILE
#
# Adapter between ImguiHost and the imgui-bundle package's ImGui (binding="bundle": from imgui_bundle import imgui),
# with the imgee package (import imgee). See _adapter_pyimgui.py for the interface; this implements the same one.
#
# What differs from pyimgui: there is no io.key_map / io.keys_down (we send
# add_key_event() with imgui.Key values), mouse/wheel go through add_*_event(),
# sizes and positions are ImVec2, flags are the *_ enums, and the font atlas is a
# managed texture the renderer must honour (see pgrenderer_bundle.py).

import os
import sys
from types import ModuleType
from typing import Any, Optional
import traceback

from XPPython3 import xp

from ._binding import BUNDLE, FLT_MAX

# imgui-bundle's Font Awesome 6 (assets/fonts), merged into the default and role fonts: see merge_font_awesome()
FONT_AWESOME = "Font_Awesome_6_Free-Solid-900.otf"

# xp.VK_* name -> imgui.Key attribute. Same set pyimgui's key_map covered.
_KEY_NAMES = {
    'VK_TAB': 'tab', 'VK_LEFT': 'left_arrow', 'VK_RIGHT': 'right_arrow',
    'VK_UP': 'up_arrow', 'VK_DOWN': 'down_arrow', 'VK_PRIOR': 'page_up',
    'VK_NEXT': 'page_down', 'VK_HOME': 'home', 'VK_END': 'end',
    'VK_INSERT': 'insert', 'VK_DELETE': 'delete', 'VK_BACK': 'backspace',
    'VK_SPACE': 'space', 'VK_ENTER': 'enter', 'VK_RETURN': 'enter',
    'VK_ESCAPE': 'escape',
}
# All letters and digits, so Ctrl+<any letter> shortcuts are visible to imgui.is_key_pressed()
# (pyimgui's key_map only needed A C V X Y Z for its built-in text-edit shortcuts). Key events
# don't insert text: characters still arrive through add_input_character().
_KEY_NAMES.update({f'VK_{c}': c.lower() for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'})
_KEY_NAMES.update({f'VK_{d}': f'_{d}' for d in '0123456789'})
# = and - (main keyboard and keypad), e.g. for Ctrl+= / Ctrl+- zoom shortcuts.
_KEY_NAMES.update({'VK_EQUAL': 'equal', 'VK_MINUS': 'minus',
                   'VK_ADD': 'keypad_add', 'VK_SUBTRACT': 'keypad_subtract'})


def _loge(s: str) -> None:
    xp.log(f'{s}\n{traceback.format_exc()}')


# The system clipboard for every window (macOS, Linux). Dear ImGui has its own only on Windows; on macOS and Linux it keeps a
# private buffer per window (ImGui context), so text copied (Ctrl+C, imgee.copy_button, Markdown's Copy) could not
# be pasted anywhere else. utils.paste covers macOS (pbcopy/pbpaste), Windows and Linux (xsel/xclip).
def _clipboard_get(_ctx: Any) -> str:
    try:
        from XPPython3.utils import paste
        return '\n'.join(paste.getClipboard())
    except Exception:  # pylint: disable=broad-except   (never raise into ImGui)
        _loge('[xp_imgui] reading the clipboard failed')
        return ''


def _clipboard_set(_ctx: Any, text: str) -> None:
    try:
        from XPPython3.utils import paste
        paste.putClipboard(text)
    except Exception:  # pylint: disable=broad-except
        _loge('[xp_imgui] writing the clipboard failed')


# ImGee asks its host about "the window being drawn" through callbacks which take no arguments: is the pointer
# a VR laser wand (it cannot hover: a tooltip opened by a click stays open; choice controls step at most every
# 0.4 s, as a VR thumbstick repeats fast), and is the window being moved (tooltips hidden). As ImgWindow
# (ImgWindow's contrib/imgee.h). Each host keeps its answers in vrWand / windowMoving, refreshed every frame.
VR_WAND_WHEEL_INTERVAL = 0.4
_hooksInstalled = False


def install_host_hooks(imgee: ModuleType) -> None:
    """Register the callbacks, once per load of this module (a reload replaces them). Needs imgee 1.7.2+."""
    global _hooksInstalled
    tt = imgee.timed_tooltip
    if _hooksInstalled or not hasattr(tt, "set_host_hoverless_pointer_callback"):
        return
    _hooksInstalled = True
    from .host import drawingHost

    def vr_wand() -> bool:
        host = drawingHost()
        return host is not None and host.vrWand

    def window_moving() -> bool:
        host = drawingHost()
        return host is not None and host.windowMoving

    def wheel_interval() -> float:
        return VR_WAND_WHEEL_INTERVAL if vr_wand() else 0.0

    tt.set_host_hoverless_pointer_callback(vr_wand)
    tt.set_host_window_moving_callback(window_moving)
    imgee.set_discrete_wheel_min_interval_callback(wheel_interval)


class BundleAdapter:
    """The imgui-bundle package's ImGui, with the imgee package."""
    name = BUNDLE

    def __init__(self, module: Optional[ModuleType] = None) -> None:
        if module is None:
            module = self._import()
        self.imgui = imgui = module
        # Virtual key (0-255) -> imgui.Key
        self._keymap: dict[int, Any] = {}
        for vkName, keyName in _KEY_NAMES.items():
            vk = getattr(xp, vkName, None)
            if vk is not None:
                self._keymap[int(vk) & 0xff] = getattr(imgui.Key, keyName)
        self._pressed: set[Any] = set()
        imgee = self.import_imgee()
        if imgee is not None:
            try:
                install_host_hooks(imgee)
            except Exception:  # pylint: disable=broad-except
                _loge('[xp_imgui] could not register ImGee host callbacks (VR, window moves)')

    @staticmethod
    def _import() -> ModuleType:
        try:
            from imgui_bundle import imgui
        except ImportError as e:
            raise ImportError("xp_imgui windows need the imgui-bundle and imgee packages in XPPython3's Python "
                              f"(XPPython3 installs them; restart X-Plane once that has finished): {e}") from e
        return imgui

    @staticmethod
    def import_imgee() -> Optional[ModuleType]:
        """The imgee package, or None (logged) if it cannot be imported: windows then work without ImGee's fonts."""
        try:
            import imgee                             # (the imgee package)
        except ImportError as e:                     # not installed, or built for another imgui-bundle release
            xp.log(f"[xp_imgui] no imgee: {e}")
            return None
        return imgee

    # ---- context -------------------------------------------------------------

    def create_context(self) -> Any:
        return self.imgui.create_context()

    def set_current_context(self, ctx: Any) -> None:
        self.imgui.set_current_context(ctx)

    def get_current_context(self) -> Any:
        return self.imgui.get_current_context()

    def destroy_context(self, ctx: Any) -> None:
        self.imgui.set_current_context(ctx)
        self.imgui.destroy_context(ctx)

    def get_io(self) -> Any:
        return self.imgui.get_io()

    def setup_style(self) -> None:
        self.imgui.get_style().window_rounding = 0

    def configure_io(self, io: Any) -> None:
        io.config_mac_osx_behaviors = False
        io.config_windows_resize_from_edges = False
        io.config_nav_capture_keyboard = False     # was ConfigFlags_NavNoCaptureKeyboard
        io.set_ini_filename(None)                  # never write self.imgui.ini into X-Plane's folder
        if sys.platform != 'win32':                # (Windows: Dear ImGui's own Win32 clipboard)
            pio = self.imgui.get_platform_io()     # (this window's context is current)
            pio.platform_get_clipboard_text_fn = _clipboard_get
            pio.platform_set_clipboard_text_fn = _clipboard_set
        # The renderers honour managed textures (the font atlas) and vertex offsets.
        io.backend_flags |= self.imgui.BackendFlags_.renderer_has_textures
        io.backend_flags |= self.imgui.BackendFlags_.renderer_has_vtx_offset

    def load_font(self, io: Any, path: str, size: float) -> None:
        """Make `path` the default font. Must run before the first frame so it is
        the first font in the atlas. Glyphs are baked on demand (ImGui 1.92+), so no
        glyph ranges are needed: Greek, accents, arrows etc. just work if the font has them. Font Awesome's
        icons are merged in (their code points are private: they never replace one of the font's own glyphs)."""
        font = io.fonts.add_font_from_file_ttf(path, size)
        if font is None:
            raise RuntimeError("add_font_from_file_ttf failed")
        self.merge_font_awesome(io, size)

    def merge_font_awesome(self, io: Any, size: float) -> None:
        """Merge imgui-bundle's Font Awesome 6 (Free, Solid) into the font just added, so its icons draw in any
        text: imgui.text(f"{fa.ICON_FA_GEAR} Settings") with `from imgui_bundle import icons_fontawesome_6 as fa`.
        Glyphs are baked on demand (ImGui 1.92+): unused icons cost nothing. Skipped if the font is missing."""
        bundle = sys.modules.get("imgui_bundle")
        if bundle is None or not getattr(bundle, "__file__", None):
            return
        path = os.path.join(os.path.dirname(bundle.__file__), "assets", "fonts", FONT_AWESOME)
        if os.path.exists(path):
            cfg = self.imgui.ImFontConfig()
            cfg.merge_mode = True
            io.fonts.add_font_from_file_ttf(path, size, cfg)

    def load_default_font(self, io: Any, size: float) -> None:
        """The default font when none is given: ImGee's Roboto (imgee.FONT_DIR), with X-Plane's DejaVuSans
        merged in, if X-Plane has it, for what Roboto lacks (arrows, most symbols); Font Awesome's icons come with
        load_font(). Without imgee (a "bundle" window needs no imgee): DejaVuSans alone."""
        imgee = self.import_imgee()
        if imgee is not None:
            self.load_font(io, os.path.join(imgee.FONT_DIR, "Roboto-Regular.ttf"), size)
        try:
            dejavu: Optional[str] = os.path.join(xp.getSystemPath(), "Resources", "fonts", "DejaVuSans.ttf")
        except Exception:  # pylint: disable=broad-except
            dejavu = None                            # (no X-Plane: Roboto alone)
        if dejavu is not None and imgee is None:
            self.load_font(io, dejavu, size)
        elif dejavu is not None and os.path.exists(dejavu):
            cfg = self.imgui.ImFontConfig()
            cfg.merge_mode = True
            io.fonts.add_font_from_file_ttf(dejavu, size, cfg)

    def set_font_roles(self, io: Any, size: float) -> None:
        """Markdown's bold, italic, bold-italic, code and heading fonts, and small text -- ImGee's font roles, one set
        per context -- from ImGee's Roboto set. Without them Markdown draws **bold** in the body font and *italic* greyed
        out. Each gets Font Awesome's icons merged in too (so an icon inside **bold** or `code` still draws).
        A plugin can replace any of them: imgee.set_font_role(role, font)."""
        imgee = self.import_imgee()                         # (lazy: the context must be current)
        if imgee is None:
            return
        R, set_font_role = imgee.ImFontRole, imgee.set_font_role
        # (small, title and bold_large -- Markdown's ## and # -- too: ImGee guesses an unset one by atlas position)
        for role, name, scale in ((R.bold, "Roboto-Bold.ttf", 1.0), (R.italic, "Roboto-Italic.ttf", 1.0),
                                  (R.bold_italic, "Roboto-BoldItalic.ttf", 1.0),
                                  (R.monospace, "RobotoMono-Regular.ttf", 1.0), (R.small, "Roboto-Regular.ttf", 0.85),
                                  (R.title, "Roboto-Bold.ttf", 1.25), (R.bold_large, "Roboto-Bold.ttf", 1.5),
                                  (R.heading3, "Roboto-Bold.ttf", 1.12)):
            path = os.path.join(imgee.FONT_DIR, name)
            if os.path.exists(path):
                font = io.fonts.add_font_from_file_ttf(path, size * scale)
                if font is not None:
                    self.merge_font_awesome(io, size * scale)
                    set_font_role(role, font)
                    if role == R.monospace:
                        set_font_role(R.monospace_medium, font)

    # ---- frame ---------------------------------------------------------------

    def set_display(self, io: Any, width: float, height: float) -> None:
        io.display_size = self.imgui.ImVec2(width, height)
        io.display_framebuffer_scale = self.imgui.ImVec2(1.0, 1.0)

    def begin_frame(self, width: float, height: float, scrolling: bool = True,
                    bgAlpha: Optional[float] = None) -> None:
        self.imgui.new_frame()
        self.imgui.set_next_window_pos(self.imgui.ImVec2(0.0, 0.0), self.imgui.Cond_.always)
        self.imgui.set_next_window_size(self.imgui.ImVec2(width, height), self.imgui.Cond_.always)
        if bgAlpha is not None:
            self.imgui.set_next_window_bg_alpha(bgAlpha)
        F = self.imgui.WindowFlags_
        # As FlyWithLua's windows: a horizontal scrollbar when content is wider than the
        # window, and with scrolling off no scrollbars and no wheel scrolling at all.
        flags = F.no_title_bar | F.no_resize | F.no_collapse | F.horizontal_scrollbar
        if not scrolling:
            flags |= F.no_scrollbar | F.no_scroll_with_mouse
        self.imgui.begin("X-Plane", None, flags)

    def end_frame(self) -> Any:
        self.imgui.end()
        self.imgui.render()
        return self.imgui.get_draw_data()

    # ---- input ---------------------------------------------------------------

    def end_text_input(self) -> None:
        """Deactivate whatever widget is active (a text field being edited): io.want_text_input
        then goes false, so the host stops taking keyboard focus for it."""
        self.imgui.internal.clear_active_id()

    def release_all_keys(self, io: Any) -> None:
        # otherwise we'll think any keys used to defocus the keyboard are still down!
        for key in self._pressed:
            io.add_key_event(key, False)
        self._pressed.clear()

    def handle_key(self, io: Any, inKey: int, inFlags: int, inVirtualKey: int) -> None:
        down = (inFlags & xp.UpFlag) != xp.UpFlag
        shift = (inFlags & xp.ShiftFlag) == xp.ShiftFlag
        alt = (inFlags & xp.OptionAltFlag) == xp.OptionAltFlag
        ctrl = (inFlags & xp.ControlFlag) == xp.ControlFlag
        io.add_key_event(self.imgui.Key.mod_shift, shift)
        io.add_key_event(self.imgui.Key.mod_alt, alt)
        io.add_key_event(self.imgui.Key.mod_ctrl, ctrl)

        # if you press and hold a key, the flags will actually be down, 0, 0, ..., up
        # so the key always has to be considered as pressed unless the up flag is set
        key = self._keymap.get(inVirtualKey & 0xff)
        if key is not None:
            io.add_key_event(key, down)
            if down:
                self._pressed.add(key)
            else:
                self._pressed.discard(key)
        try:
            if down and not ctrl and not alt and chr(inKey).isprintable():
                io.add_input_character(inKey)
        except Exception:  # pylint: disable=broad-except
            _loge(f'failed to add key: {inKey}, vk: {inVirtualKey}')

    def set_mouse_pos(self, io: Any, x: float, y: float) -> None:
        io.add_mouse_pos_event(x, y)

    def invalidate_mouse(self, io: Any) -> None:
        io.add_mouse_pos_event(-FLT_MAX, -FLT_MAX)  # "no mouse": clears hover

    def set_draw_cursor(self, io: Any, on: bool) -> None:
        io.mouse_draw_cursor = on                   # ImGui draws the cursor itself

    def set_mouse_button(self, io: Any, down: bool) -> None:
        io.add_mouse_button_event(0, down)

    def add_wheel(self, io: Any, axis: int, clicks: int) -> None:
        if axis == 1:
            io.add_mouse_wheel_event(clicks, 0)
        else:
            io.add_mouse_wheel_event(0, clicks)

    # ---- renderer ------------------------------------------------------------

    def make_renderer(self, host: Any, contentType: int) -> Any:
        """Imported lazily so a panel-graphics host never needs PyOpenGL."""
        if contentType == xp.WindowContentTypePanelGraphics:
            from .pgrenderer_bundle import XPPanelGraphicsRenderer
            return XPPanelGraphicsRenderer(host)
        from .xprenderer_bundle import XPRenderer
        return XPRenderer(host)
