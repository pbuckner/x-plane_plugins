"""The system clipboard for ImGui text fields (Canvas, Console).

On macOS and Linux, XPPython3's Dear ImGui has no clipboard of its own beyond a private buffer per window
(ImGui context): text copied (^C, or a kill) in one window could not be pasted anywhere else. use_system()
points the current context's clipboard at the system's (XPPython3.utils.paste), so copy, kill and paste work
across windows and applications (on every platform: utils.paste covers macOS, Windows and Linux).
"""
from XPPython3.utils import paste
from XPPython3.xp_imgui import imgui

UNDO_KEY = 0x20000A    # stb_textedit's STB_TEXTEDIT_K_UNDO, for imgui.internal.InputTextState.on_key_pressed()


def _get(_ctx: object) -> str:
    return '\n'.join(paste.getClipboard())


def _set(_ctx: object, text: str) -> None:
    paste.putClipboard(text)


def use_system() -> None:
    """Call at the start of a draw callback: the first time in a window, sets its clipboard hooks."""
    pio = imgui.get_platform_io()
    if pio.platform_set_clipboard_text_fn is not _set:    # (ImGui's default: its private buffer)
        pio.platform_get_clipboard_text_fn = _get
        pio.platform_set_clipboard_text_fn = _set


def undo(widget_id: int) -> None:
    """ImGui's own undo (as its Ctrl+Z) in the active InputText widget_id. Call before drawing the widget:
    it then writes the undone text back to your string."""
    state = imgui.internal.get_input_text_state(widget_id)
    if state is not None:
        state.on_key_pressed(UNDO_KEY)
