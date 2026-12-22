"""ImGui Canvas -- draw in an xp_imgui window, live: edit the code, see the window change (part of I_PI_Devel).

The editor, toolbar and the rest are Canvas's (devel/canvas.py); this is what is ImGui's:

  * the display window is an xp_imgui window: the code's draw(windowID, refCon) is its draw function, drawing with
    XPPython3's ImGui (and ImGee) -- see the Examples menu
  * the code sees imgui, imgee (and its markdown and timed_tooltip submodules), xp,
    V2 (ImVec2), V4 (ImVec4) -- besides Canvas's math, time, random, STATE, print, log
  * ImGui's stacks (an unbalanced push/pop, begin/end) are recovered after every draw(); an exception in draw()
    pauses it, the display showing the traceback with Retry buttons
  * drawAfter(windowID, refCon) (optional; or method-style drawAfter(self, windowID, refCon)): called after ImGui
    has drawn the window, each frame -- as an xp_imgui.Window's drawAfter -- drawing with panel graphics (the
    display's content type) over the ImGui widgets. (Panel graphics drawn in draw() runs before ImGui, under its
    window background: hidden.) refCon as draw()'s; TRANSLATE and SCALE apply to it as in Panel Canvas
    (SCALE scales the ImGui drawing too: it lays out in a WIDTH x HEIGHT window, stretched to fit); what it leaves
    pushed is popped after it; ImGui calls there raise (ImGui's frame is over); an exception pauses the display
    (myDrawAfter is another name for it: drawAfter, if defined, else myDrawAfter)
  * `STATE` starts with (again after Reset state), for drawAfter()'s panel graphics -- as Panel Canvas's:
        STATE.font            a panel graphics font (Roboto), for xp.fontDrawString() & co.
        STATE.WHITE, STATE.BLACK   packed colors (xp.makeColor)

Open it from  XPPython3 > Devel > ImGui Canvas  or the command XPPython3/devel/imgui_canvas.
The windows are made by I_PI_Devel.py (or, without X-Plane, by tools/standalone.py imgui-canvas).
Its sketches (autosave.py, Open... / Save...) and prefs.json are in Output/preferences/XPPython3_Canvas.
Log lines are tagged [ImGuiCanvas].
"""
from typing import Any, Optional

from XPPython3 import xp
import imgee
from imgui_bundle import imgui
from imgee import markdown, timed_tooltip

from . import clipboard
from .canvas import RED, ROBOTO, V2, V4, Canvas, ImguiSandbox
from .panel_canvas import CountingXP


class ImguiCanvas(Canvas):
    """A Canvas whose display is an xp_imgui window: the code draws with ImGui."""

    NAME = "ImGui Canvas"
    TAG = "[ImGuiCanvas]"
    SLUG = "imgui-canvas"
    SKETCH_SUBDIR = "XPPython3_Canvas"      # (the folder of the Canvas this was: its sketches carry on)
    SKETCH_ENV = "CANVAS_DIR"
    EXAMPLES_SUBDIR = "imgui"         # the Examples menu: examples/imgui/*.py
    AFTER_HOOK = "drawAfter"          # as an xp_imgui.Window's drawAfter: panel graphics over the ImGui window
    UNBALANCED = "ImGui calls"
    INJECTED = {"imgui", "imgee", "markdown", "timed_tooltip", "xp",
                "V2", "V4"}
    HINTS_NAMES = ""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.xp = CountingXP()                  # (drawAfter()'s panel graphics pushes: popped after it)
        self.imgui_sandbox = ImguiSandbox()     # drawAfter()'s ImGui calls: harmless, then an error
        self.after_warning: Optional[str] = None   # drawAfter() left panel graphics pushed (reported once)
        self.font: Any = None                   # STATE.font, WHITE, BLACK: as Panel Canvas's (see seed_state())
        try:
            self.font = xp.createFont(xp.CharSetASCII)
            if self.font is not None:
                xp.fontAddFace(self.font, ROBOTO)
        except Exception:  # pylint: disable=broad-except
            self.font = None                    # (no panel graphics fonts: STATE.font is None)
        self.white = xp.makeColor(1.0, 1.0, 1.0, 1.0)
        self.black = xp.makeColor(0.0, 0.0, 0.0, 1.0)
        super().__init__(*args, **kwargs)

    def namespace(self) -> dict:
        ns = super().namespace()
        ns.update({"imgui": imgui, "imgee": imgee, "markdown": markdown, "timed_tooltip": timed_tooltip,
                   "xp": self.xp, "V2": V2, "V4": V4})
        return ns

    def seed_state(self) -> None:
        """drawAfter()'s panel graphics: the same font and colors as Panel Canvas's STATE."""
        self.state.font = self.font
        self.state.WHITE = self.white
        self.state.BLACK = self.black

    def cleanup(self) -> None:
        super().cleanup()
        self.imgui_sandbox.destroy()
        if self.font is not None:
            try:
                xp.destroyFont(self.font)
            except Exception:  # pylint: disable=broad-except
                pass
            self.font = None

    # ---- drawAfter: panel graphics over the ImGui window ------------------------------

    def display_draw_after(self, windowID: Any = None, _refCon: Any = None) -> None:
        """The display window's drawAfter (installed by display_draw()): the code's drawAfter(), if it has one,
        after ImGui has drawn the window -- with TRANSLATE / SCALE, as Panel Canvas's draw()."""
        if self.after_fn is None or self.draw_error is not None or self.draw_fn is None:
            return
        geometry = xp.getWindowGeometry(windowID) if windowID is not None else None
        if not geometry:
            return
        left, top, right, bottom = geometry
        translate, scale = self.draw_transform(float(right - left), float(top - bottom))
        transformed = translate or scale is not None
        if transformed:
            xp.transformPush()                       # (xp's own: not counted as the code's)
            xp.transformTranslate(left, bottom)      # TRANSLATE: (0, 0) at the bottom-left ...
            if scale is not None:
                xp.transformScale(*scale)            # SCALE: ... and a WIDTH x HEIGHT window's coordinates
            if not translate:
                xp.transformTranslate(-left, -bottom)
        self.xp.reset()
        try:
            with self.imgui_sandbox:
                self.call_after(windowID)
            if self.imgui_sandbox.used:
                raise RuntimeError("drawAfter() called ImGui: ImGui's frame is over by now (draw ImGui in draw())")
        except Exception as e:  # pylint: disable=broad-except
            text, line = self.user_traceback(e, self.running_file or "")
            where = f", line {line}" if line is not None else ""
            self.draw_error = text
            self.draw_error_status = (f"drawAfter() raised{where}: {type(e).__name__}: {e} -- paused\n{text}", line)
            self.set_error(*self.draw_error_status)
        finally:
            unbalanced = self.xp.recover()
            msg = ("drawAfter() left unbalanced (recovered): " + ", ".join(unbalanced)) if unbalanced else None
            if msg != self.after_warning:
                self.after_warning = msg
                if msg:
                    self.print_(msg)
            if transformed:
                xp.transformPop()

    # ---- the display window ---------------------------------------------------------

    def display_draw(self, windowID: Any = None, refCon: Any = None) -> None:
        clipboard.use_system()                               # (the code's text fields: the system clipboard)
        win = self.display_win                               # (its drawAfter: ours, which runs the code's)
        if win is not None and getattr(win, "getDrawAfter", None) is not None and win.getDrawAfter() is None:
            win.setDrawAfter(self.display_draw_after)
        self.keep_aspect(windowID)                           # SCALE: WIDTH : HEIGHT, however it is resized
        self.content_scale(windowID)
        io = imgui.get_io()
        io.config_error_recovery_enable_assert = False       # ImGui's recoverable errors: recover, don't raise
        if self.draw_error is not None:
            self.draw_paused()
            return
        if self.draw_fn is None:
            imgui.text_disabled("No code is running: apply some in the editor.")
            return
        saved = imgui.internal.ErrorRecoveryState()
        imgui.internal.error_recovery_store_state(saved)
        # While draw() runs and is recovered from, no tooltip over the display nor a log line per frame:
        # unbalanced() reports it, once. (new_frame() requires one of them on, so back on afterwards.)
        io.config_error_recovery_enable_tooltip = io.config_error_recovery_enable_debug_log = False
        try:
            self.call_draw(windowID, refCon)
        except Exception as e:  # pylint: disable=broad-except
            text, line = self.user_traceback(e, self.running_file or "")
            self.draw_error = text
            self.draw_error_status = (f"draw() raised, line {line}: {type(e).__name__}: {e} -- paused\n{text}", line)
            self.set_error(*self.draw_error_status)
        finally:
            after = imgui.internal.ErrorRecoveryState()
            imgui.internal.error_recovery_store_state(after)
            self.unbalanced(saved, after)
            imgui.internal.error_recovery_try_to_recover_state(saved)
            io.config_error_recovery_enable_tooltip = io.config_error_recovery_enable_debug_log = True

    def content_scale(self, windowID: Any) -> None:
        """SCALE: ImGui too, not only drawAfter() -- it lays out in a WIDTH x HEIGHT window, stretched to fill
        the display (Window.setContentScale()), as Panel Canvas's draw() is. Unscaled while paused (the
        traceback) or with nothing running. Takes effect from the next frame (this one's layout is under way)."""
        win = self.display_win
        if win is None or getattr(win, "setContentScale", None) is None:   # (e.g. tools/standalone.py's)
            return
        scale = None
        geometry = xp.getWindowGeometry(windowID) if windowID is not None else None
        if geometry and self.draw_fn is not None and self.draw_error is None:
            left, top, right, bottom = geometry
            _, scale = self.draw_transform(float(right - left), float(top - bottom))
        win.setContentScale(*(scale or (1.0, 1.0)))

    STACKS = (("window", "begin/end"), ("id", "push_id/pop_id"), ("tree", "tree_node/tree_pop"),
              ("color", "push_style_color/pop_style_color"), ("style_var", "push_style_var/pop_style_var"),
              ("font", "push_font/pop_font"), ("focus_scope", "focus scope"), ("group", "begin_group/end_group"),
              ("item_flags", "push_item_flag/pop_item_flag"), ("begin_popup", "begin_popup/end_popup"),
              ("disabled", "begin_disabled/end_disabled"))

    def unbalanced(self, before: Any, after: Any) -> None:
        """Report (once per apply) the stacks draw() left unbalanced; ImGui then recovers them."""
        diffs = []
        for name, calls in self.STACKS:
            d = getattr(after, f"size_of_{name}_stack") - getattr(before, f"size_of_{name}_stack")
            if d:
                diffs.append(f"{calls} {d:+d}")
        msg = ("draw() left unbalanced (recovered): " + ", ".join(diffs)) if diffs else None
        if msg != self.warning:
            self.warning = msg
            if msg:
                self.print_(msg)

    def draw_paused(self) -> None:
        imgui.text_colored(RED, "draw() raised an exception: paused.")
        imgui.text_wrapped("Fix the code and apply it, or retry the same code.")
        if imgui.button("Retry"):
            self.draw_error = None
        imgui.same_line()
        if imgui.button("Reset state & retry"):
            self.reset_state()
        imgui.separator()
        imgui.text_wrapped(self.draw_error or "")
