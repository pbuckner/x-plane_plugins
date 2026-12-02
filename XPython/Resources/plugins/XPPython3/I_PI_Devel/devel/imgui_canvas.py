"""ImGui Canvas -- draw in an xp_imgui window, live: edit the code, see the window change (part of I_PI_Devel).

The editor, toolbar and the rest are Canvas's (devel/canvas.py); this is what is ImGui's:

  * the display window is an xp_imgui window: the code's draw(windowID, refCon) is its draw function, drawing with
    XPPython3's ImGui (and ImGee) -- see the Examples menu
  * the code sees imgui, imgee (and its widgets, markdown, badges, icons, tooltip, typography modules), xp,
    V2 (ImVec2), V4 (ImVec4) -- besides Canvas's math, time, random, state, print, log
  * ImGui's stacks (an unbalanced push/pop, begin/end) are recovered after every draw(); an exception in draw()
    pauses it, the display showing the traceback with Retry buttons

Open it from  XPPython3 > Devel > ImGui Canvas  or the command xppython3/devel/imgui_canvas.
The windows are made by I_PI_Devel.py (or, without X-Plane, by xp_imgui/tools/imgui_standalone.py imgui-canvas).
Its sketches (autosave.py, Open... / Save...) and prefs.json are in Output/preferences/XPPython3_Canvas.
Log lines are tagged [ImGuiCanvas].
"""
from typing import Any

from XPPython3 import xp
from XPPython3.xp_imgui import imgee, imgui
from XPPython3.xp_imgui.imgee import badges, icons, markdown, tooltip, typography, widgets

from . import clipboard
from .canvas import RED, V2, V4, Canvas

EXAMPLES: dict[str, str] = {}

EXAMPLES["Hello"] = '''\
# Edit this code, then press Ctrl+Enter (or Apply). With Auto-apply on, it re-runs as you type.
# draw(windowID, refCon) is the display window's draw function: it is called every frame (with the window's ID,
# and refCon -- as any xp_imgui.Window draw callback is: the two parameters are required, even if unused).
# `state` is kept across applies; enable() runs after each successful apply (as a plugin's XPluginEnable).
TITLE = "Hello, ImGui Canvas"


def enable():
    state.default(clicks=0, speed=1.0, name="pilot")


def draw(windowID, refCon):
    imgui.text(f"Hello, {state.name}!")
    _, state.name = imgui.input_text("name", state.name)
    if imgui.button(f"Clicked {state.clicks} times"):
        state.clicks += 1
        print("click", state.clicks)
    _, state.speed = imgui.slider_float("speed", state.speed, 0.0, 5.0)
    s = math.sin(time.time() * state.speed)
    imgui.progress_bar(0.5 + 0.5 * s, V2(-1, 0), f"{s:+.2f}")
'''

EXAMPLES["Flight data"] = '''\
# Datarefs: found once in enable(), read every frame in draw().
TITLE = "Flight data"

GAUGES = [  # label, dataref, min, max
    ("IAS (kt)", "sim/flightmodel/position/indicated_airspeed", 0, 250),
    ("Altitude (ft)", "sim/cockpit2/gauges/indicators/altitude_ft_pilot", 0, 20000),
    ("Vert speed (fpm)", "sim/cockpit2/gauges/indicators/vvi_fpm_pilot", -2000, 2000),
    ("Heading (deg)", "sim/cockpit2/gauges/indicators/heading_electric_deg_mag_pilot", 0, 360),
]


def enable():
    state.refs = {label: xp.findDataRef(path) for label, path, _, _ in GAUGES}


def value(label):
    ref = state.refs.get(label)
    return (xp.getDataf(ref) or 0.0) if ref else 0.0


def draw(windowID, refCon):
    for label, _, lo, hi in GAUGES:
        v = value(label)
        frac = min(max((v - lo) / (hi - lo), 0.0), 1.0)
        imgui.text(label)
        imgui.same_line(150)
        imgui.progress_bar(frac, V2(-1, 0), f"{v:,.0f}")
    compass(value("Heading (deg)"))


def compass(heading, radius=70):
    dl = imgui.get_window_draw_list()
    p = imgui.get_cursor_screen_pos()
    c = V2(p.x + radius + 10, p.y + radius + 10)
    white = imgui.get_color_u32(V4(1, 1, 1, 1))
    dl.add_circle(c, radius, white, 64, 2.0)
    for i, name in enumerate("NESW"):
        a = math.radians(i * 90 - heading)
        dl.add_text(V2(c.x + math.sin(a) * (radius - 14) - 4, c.y - math.cos(a) * (radius - 14) - 7), white, name)
    dl.add_line(V2(c.x, c.y - radius + 2), V2(c.x, c.y - radius + 20), imgui.get_color_u32(V4(1, 0.5, 0, 1)), 3.0)
    imgui.dummy(V2(2 * radius + 20, 2 * radius + 20))
'''

EXAMPLES["Drawing"] = '''\
# The window's draw list: shapes animated with time.time().
TITLE = "Drawing"


def enable():
    state.default(count=12, size=10.0, color=[0.3, 0.7, 1.0])


def draw(windowID, refCon):
    _, state.count = imgui.slider_int("dots", state.count, 1, 60)
    _, state.size = imgui.slider_float("size", state.size, 2.0, 30.0)
    _, state.color = imgui.color_edit3("color", state.color)
    avail = imgui.get_content_region_avail()
    p = imgui.get_cursor_screen_pos()
    w, h = max(avail.x, 50), max(avail.y, 50)
    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(p, V2(p.x + w, p.y + h), imgui.get_color_u32(V4(0.08, 0.08, 0.1, 1)), 6.0)
    t = time.time()
    r, g, b = state.color
    for i in range(state.count):
        a = t + i * 2 * math.pi / state.count
        x = p.x + w / 2 + math.cos(a) * w * 0.35
        y = p.y + h / 2 + math.sin(2 * a) * h * 0.3
        fade = 0.4 + 0.6 * i / state.count
        dl.add_circle_filled(V2(x, y), state.size, imgui.get_color_u32(V4(r * fade, g * fade, b * fade, 1)))
    imgui.dummy(V2(w, h))
'''

EXAMPLES["ImGee widgets"] = '''\
# ImGee: knobs, toggles and Markdown (imgee.widgets, imgee.markdown).
TITLE = "ImGee widgets"


def enable():
    state.default(volume=0.6, heading=180.0, lights=False)


def draw(windowID, refCon):
    markdown.text_wrapped("**ImGee** widgets. *Double-click* a knob to reset it; the wheel turns it too.")
    _, state.volume = widgets.knob_percent("Volume", state.volume, 0.6)
    imgui.same_line()
    _, state.heading = widgets.knob_with_reset("HDG", state.heading, 180.0, 0.0, 359.0, "%.0f")
    _, state.lights = widgets.toggle_button("Landing lights", state.lights)
    markdown.text(f"<badge>{'ON' if state.lights else 'OFF'}</badge> volume **{state.volume:.0%}**, "
                  f"heading `{state.heading:03.0f}`")
'''

EXAMPLES["Flight loop"] = '''\
# enable() / disable(): what the code registers with X-Plane -- here a flight loop -- is registered in enable() and
# unregistered in disable(), as a plugin does in XPluginEnable / XPluginDisable. Without disable(), every apply
# would add another flight loop, the old ones still calling the replaced code. (Apply a few times, or Reset state:
# still one loop. Without X-Plane -- imgui_standalone -- flight loops don't run: the count stays 0.)
TITLE = "Flight loop"


def enable():
    state.calls = 0
    state.loop = xp.createFlightLoop(count)
    xp.scheduleFlightLoop(state.loop, -1)            # call it next frame


def count(since, elapsed, counter, refCon):
    state.calls += 1
    return -1                                        # ... and the frame after that


def disable():
    if state.loop is not None:
        xp.destroyFlightLoop(state.loop)
    state.loop = None


def draw(windowID, refCon):
    imgui.text(f"flight loop calls: {state.calls}")
    imgui.text_wrapped("enable() created it; disable() destroys it: apply again, or Reset state -- still one loop.")
'''

EXAMPLES["Method-style"] = '''\
# Method-style: enable / draw / disable written as they would be as methods of a plugin's class, so the code moves
# between the two almost unchanged. `self` is `state` (kept across applies): self.clicks here is state.clicks.
TITLE = "Method-style"


def enable(self):
    self.default(clicks=0, speed=1.0)


def draw(self, windowID, refCon):
    imgui.text(f"window {windowID}, refCon {refCon!r}")
    if imgui.button(f"Clicked {self.clicks} times"):
        self.clicks += 1
    _, self.speed = imgui.slider_float("speed", self.speed, 0.0, 5.0)
    imgui.progress_bar(0.5 + 0.5 * math.sin(time.time() * self.speed), V2(-1, 0))


def disable(self):
    print(f"disable: clicked {self.clicks} times")
'''

EXAMPLES["Errors and recovery"] = '''\
# What happens on errors:
#  - a syntax error, or an exception while the module runs: the last good code keeps running
#  - an exception in draw(): draw() pauses, the display shows the traceback and a Retry button
#  - an unbalanced push/pop or begin/end: ImGui's stacks are recovered after each draw()
TITLE = "Errors and recovery"


def draw(windowID, refCon):
    imgui.push_style_color(imgui.Col_.text, imgui.get_color_u32(V4(1, 0.5, 0.5, 1)))
    imgui.text("This push_style_color() is never popped: it is recovered after draw().")
    imgui.begin_group()
    imgui.text("Nor is this begin_group() ended.")
    if imgui.button("Raise an exception"):
        raise ValueError("raised on purpose -- fix it, or press Retry")
'''

DEFAULT_EXAMPLE = "Hello"


class ImguiCanvas(Canvas):
    """A Canvas whose display is an xp_imgui window: the code draws with ImGui."""

    NAME = "ImGui Canvas"
    TAG = "[ImGuiCanvas]"
    SLUG = "imgui-canvas"
    SKETCH_SUBDIR = "XPPython3_Canvas"      # (the folder of the Canvas this was: its sketches carry on)
    SKETCH_ENV = "CANVAS_DIR"
    EXAMPLES = EXAMPLES
    DEFAULT_EXAMPLE = DEFAULT_EXAMPLE
    UNBALANCED = "ImGui calls"
    INJECTED = {"imgui", "imgee", "widgets", "markdown", "badges", "icons", "tooltip", "typography", "xp",
                "V2", "V4"}
    HINTS_NAMES = ("Both know the code's own names (`imgui`, `xp`, `state`, ...), what the running code defines, "
                   "and the names in the editor's text. Local variables complete by name, but not their attributes "
                   "(`dl.` after `dl = imgui.get_window_draw_list()`): they only exist while `draw()` runs.")

    def namespace(self) -> dict:
        ns = super().namespace()
        ns.update({"imgui": imgui, "imgee": imgee, "widgets": widgets, "markdown": markdown, "badges": badges,
                   "icons": icons, "tooltip": tooltip, "typography": typography, "xp": xp, "V2": V2, "V4": V4})
        return ns

    # ---- the display window ---------------------------------------------------------

    def display_draw(self, windowID: Any = None, refCon: Any = None) -> None:
        clipboard.use_system()                               # (the code's text fields: the system clipboard)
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
