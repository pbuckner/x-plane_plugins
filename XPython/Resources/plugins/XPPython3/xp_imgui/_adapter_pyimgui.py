#####################################
# YOU SHOULD NOT NEED TO MODIFY THIS FILE
#
# Adapter between ImguiHost and the original `imgui` (pyimgui) binding.
# ImguiHost never touches a binding directly; it calls the methods below.
# _adapter_bundle.py implements the same interface for imgui-bundle's ImGui.
#
# Interface (all `io` arguments are the binding's own io object):
#   name, imgui
#   create_context() / set_current_context(ctx) / destroy_context(ctx)
#   get_io() / setup_style() / configure_io(io)
#   set_display(io, width, height)
#   begin_frame(width, height, scrolling, bgAlpha) / end_frame() -> draw_data
#   handle_key(io, inKey, inFlags, inVirtualKey)
#   release_all_keys(io)
#   set_mouse_pos(io, x, y) / set_mouse_button(io, down) / add_wheel(io, axis, clicks)
#   invalidate_mouse(io) / set_draw_cursor(io, on)
#   make_renderer(host, contentType)

import sys
from typing import Any, Optional
import traceback

import imgui
from XPPython3 import xp

from ._binding import FLT_MAX, PYIMGUI


def _loge(s: str) -> None:
    xp.log(f'{s}\n{traceback.format_exc()}')


# The system clipboard, as in _adapter_bundle.py: on macOS and Linux Dear ImGui only has a private one per window.
def _clipboard_get() -> str:
    try:
        from XPPython3.utils import paste
        return '\n'.join(paste.getClipboard())
    except Exception:  # pylint: disable=broad-except   (never raise into ImGui)
        _loge('[xp_imgui] reading the clipboard failed')
        return ''


def _clipboard_set(text: str) -> None:
    try:
        from XPPython3.utils import paste
        paste.putClipboard(text)
    except Exception:  # pylint: disable=broad-except
        _loge('[xp_imgui] writing the clipboard failed')


class PyImguiAdapter:
    name = PYIMGUI

    def __init__(self) -> None:
        self.imgui = imgui

    # ---- context -------------------------------------------------------------

    def create_context(self) -> Any:
        return imgui.create_context()

    def set_current_context(self, ctx: Any) -> None:
        imgui.set_current_context(ctx)

    def get_current_context(self) -> Any:
        return imgui.get_current_context()

    def destroy_context(self, ctx: Any) -> None:
        # (Bug in older version of imgui.cpp destroys 'current context' rather
        #  than the one passed it, so we set_current just to be sure.)
        imgui.set_current_context(ctx)
        imgui.destroy_context(ctx)

    def get_io(self) -> Any:
        return imgui.get_io()

    def setup_style(self) -> None:
        imgui.get_style().window_rounding = 0

    def configure_io(self, io: Any) -> None:
        io.config_mac_osx_behaviors = False
        try:
            io.config_resize_windows_from_edges = False
        except AttributeError:
            io.config_windows_resize_from_edges = False
        io.config_flags = imgui.CONFIG_NAV_NO_CAPTURE_KEYBOARD

        if sys.platform != 'win32':                # (Windows: Dear ImGui's own Win32 clipboard)
            io.get_clipboard_text_fn = _clipboard_get
            io.set_clipboard_text_fn = _clipboard_set

        km = io.key_map
        km[imgui.KEY_TAB] = xp.VK_TAB
        km[imgui.KEY_LEFT_ARROW] = xp.VK_LEFT
        km[imgui.KEY_RIGHT_ARROW] = xp.VK_RIGHT
        km[imgui.KEY_UP_ARROW] = xp.VK_UP
        km[imgui.KEY_DOWN_ARROW] = xp.VK_DOWN
        km[imgui.KEY_PAGE_UP] = xp.VK_PRIOR
        km[imgui.KEY_PAGE_DOWN] = xp.VK_NEXT
        km[imgui.KEY_HOME] = xp.VK_HOME
        km[imgui.KEY_END] = xp.VK_END
        km[imgui.KEY_INSERT] = xp.VK_INSERT
        km[imgui.KEY_DELETE] = xp.VK_DELETE
        km[imgui.KEY_BACKSPACE] = xp.VK_BACK
        km[imgui.KEY_SPACE] = xp.VK_SPACE
        km[imgui.KEY_ENTER] = xp.VK_RETURN         # the main key; VK_ENTER is the keypad's
        km[imgui.KEY_PAD_ENTER] = xp.VK_ENTER
        km[imgui.KEY_ESCAPE] = xp.VK_ESCAPE
        km[imgui.KEY_A] = xp.VK_A
        km[imgui.KEY_C] = xp.VK_C
        km[imgui.KEY_V] = xp.VK_V
        km[imgui.KEY_X] = xp.VK_X
        km[imgui.KEY_Y] = xp.VK_Y
        km[imgui.KEY_Z] = xp.VK_Z

    def load_font(self, io: Any, path: str, size: float) -> None:
        """Make `path` the default font, with pyimgui's default (Latin) glyph ranges.
        Runs before the renderer is created, which uploads the atlas."""
        io.fonts.add_font_from_file_ttf(path, size)

    def load_default_font(self, io: Any, size: float) -> None:
        """The default font when none is given: ImGui's built-in one (basic Latin), as always."""

    def set_font_roles(self, io: Any, size: float) -> None:
        """ImGee's font roles: none (pyimgui has no ImGee)."""

    # ---- frame ---------------------------------------------------------------

    def set_display(self, io: Any, width: float, height: float) -> None:
        io.display_size = width, height
        io.display_fb_scale = 1.0, 1.0

    def begin_frame(self, width: float, height: float, scrolling: bool = True,
                    bgAlpha: Optional[float] = None) -> None:
        imgui.new_frame()
        imgui.set_next_window_position(0.0, 0.0, imgui.ALWAYS)
        imgui.set_next_window_size(width, height, imgui.ALWAYS)
        if bgAlpha is not None:
            imgui.set_next_window_bg_alpha(bgAlpha)
        # As FlyWithLua's windows: a horizontal scrollbar when content is wider than the
        # window, and with scrolling off no scrollbars and no wheel scrolling at all.
        flags = (imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_RESIZE | imgui.WINDOW_NO_COLLAPSE
                 | imgui.WINDOW_HORIZONTAL_SCROLLING_BAR)
        if not scrolling:
            flags |= imgui.WINDOW_NO_SCROLLBAR | imgui.WINDOW_NO_SCROLL_WITH_MOUSE
        imgui.begin("X-Plane", flags=flags)

    def end_frame(self) -> Any:
        imgui.end()
        imgui.render()
        return imgui.get_draw_data()

    # ---- input ---------------------------------------------------------------

    def end_text_input(self) -> None:
        """Deactivate the active widget, if this pyimgui exposes a way to (it may not: the host's
        keyboard-released latch then keeps focus with X-Plane until the next click in the window)."""
        clear = getattr(getattr(self.imgui, 'internal', None), 'clear_active_id', None)
        if clear is not None:
            try:
                clear()
            except Exception:  # pylint: disable=broad-except
                pass

    def release_all_keys(self, io: Any) -> None:
        # otherwise we'll think any keys used to defocus the keyboard are still down!
        for i, _val in enumerate(io.keys_down):
            io.keys_down[i] = False

    def handle_key(self, io: Any, inKey: int, inFlags: int, inVirtualKey: int) -> None:
        # if you press and hold a key, the flags will actually be down, 0, 0, ..., up
        # so the key always has to be considered as pressed unless the up flag is set
        try:
            io.keys_down[inVirtualKey & 0xff] = (inFlags & xp.UpFlag) != xp.UpFlag
        except IndexError:
            _loge(f'IndexError for inKey: {inKey}, inVirtualKey: {inVirtualKey} / {inVirtualKey & 0xff}')
            return
        io.key_shift = (inFlags & xp.ShiftFlag) == xp.ShiftFlag
        io.key_alt = (inFlags & xp.OptionAltFlag) == xp.OptionAltFlag
        io.key_ctrl = (inFlags & xp.ControlFlag) == xp.ControlFlag
        try:
            if (inFlags & xp.UpFlag) != xp.UpFlag and not io.key_ctrl and not io.key_alt and chr(inKey).isprintable():
                io.add_input_character(inKey)
        except Exception:  # pylint: disable=broad-except
            _loge(f'failed to add key: {inKey}, vk: {inVirtualKey}')

    def set_mouse_pos(self, io: Any, x: float, y: float) -> None:
        io.mouse_pos = x, y

    def invalidate_mouse(self, io: Any) -> None:
        io.mouse_pos = -FLT_MAX, -FLT_MAX          # "no mouse": clears hover

    def set_draw_cursor(self, io: Any, on: bool) -> None:
        io.mouse_draw_cursor = on                  # ImGui draws the cursor itself

    def set_mouse_button(self, io: Any, down: bool) -> None:
        io.mouse_down[0] = down

    def add_wheel(self, io: Any, axis: int, clicks: int) -> None:
        if axis == 1:
            io.mouse_wheel_horizontal += clicks
        else:
            io.mouse_wheel += clicks

    # ---- renderer ------------------------------------------------------------

    def make_renderer(self, host: Any, contentType: int) -> Any:
        """Imported lazily so a panel-graphics host never needs PyOpenGL."""
        if contentType == xp.WindowContentTypePanelGraphics:
            try:
                from .pgrenderer import XPPanelGraphicsRenderer
            except ImportError as e:
                raise RuntimeError("WindowContentTypePanelGraphics needs xp_imgui/pgrenderer.py, "
                                   f"which is not available: {e}") from e
            return XPPanelGraphicsRenderer(host)
        from .xprenderer import XPRenderer
        return XPRenderer(host)
