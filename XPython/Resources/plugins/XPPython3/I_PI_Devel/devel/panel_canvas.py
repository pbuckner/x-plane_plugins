"""Panel Canvas -- draw with X-Plane's panel graphics, live: edit the code, see the window change (part of I_PI_Devel).

The editor, toolbar and the rest are Canvas's (devel/canvas.py); this is what is panel graphics':

  * the display window is an X-Plane window of content type xp.WindowContentTypePanelGraphics: the code's
    draw(windowID, refCon) is its draw function, drawing with the XPLMPanelGraphics API -- xp.lines(), xp.polygon(), xp.quadstrip(),
    xp.fontDrawString(), the transform / scissor / stencil calls, texture atlases ... -- see the Examples menu
  * in draw(), (0, 0) is the window's bottom-left corner, y up; size() is its (width, height)
  * the code sees, besides Canvas's math, time, random, state, print, log:
        xp                    XPPython3's xp -- with pushes counted, so what draw() leaves pushed is popped after it
        color(r, g, b, a=1)   a packed color (xp.makeColor)
        text(x, y, s, color=WHITE, size=14, just="left")   a string at baseline (x, y): just "left" / "center" /
                              "right", in `font`
        font                  a panel graphics font (Roboto), for xp.fontDrawString() & co.
        size()                the display window's (width, height)
        WHITE, BLACK          colors
  * what draw() leaves pushed or begun (transformPush, scissorPush, beginSetupStencilMask, beginRetainedDrawing)
    is popped / ended after it, and a stencil mask in use is cleared; an exception in draw() pauses it, the
    display showing the traceback (Apply, or Reset state, retries)

Open it from  XPPython3 > Devel > Panel Canvas  or the command xppython3/devel/panel_canvas.
The windows are made by I_PI_Devel.py (or, without X-Plane, by xp_imgui/tools/imgui_standalone.py panel-canvas,
whose stand-in for X-Plane draws the common calls with OpenGL). Its sketches (autosave.py, Open... / Save...)
and prefs.json are in Output/preferences/XPPython3_PanelCanvas. Log lines are tagged [PanelCanvas].
"""
from typing import Any, Optional

from XPPython3 import xp

from .canvas import ROBOTO, Canvas

EXAMPLES: dict[str, str] = {}

EXAMPLES["Hello"] = '''\
# Edit this code, then press Ctrl+Enter (or Apply). With Auto-apply on, it re-runs as you type.
# draw(windowID, refCon) is the display window's draw function: it is called every frame (with the window's ID, and
# refCon -- as any X-Plane window draw callback is: the two parameters are required, even if unused), drawing with
# X-Plane's panel graphics.
# (0, 0) is the window's bottom-left corner, y up; size() is its (width, height).
TITLE = "Hello, Panel Canvas"


def enable():
    state.default(speed=1.0)


def draw(windowID, refCon):
    w, h = size()
    xp.polygon(color(0.08, 0.10, 0.14), [(0, 0), (0, h), (w, h), (w, 0)])          # the background
    text(w / 2, h - 40, "Hello, Panel Canvas", size=24, just="center")

    # a spinning bar: transforms rotate everything drawn after them, until the pop
    cx, cy = w / 2, h / 2 - 20
    xp.transformPush()
    xp.transformRotate(cx, cy, (time.time() * 90 * state.speed) % 360)
    xp.polygon(color(0.3, 0.7, 1.0), [(cx - 80, cy - 8), (cx - 80, cy + 8), (cx + 80, cy + 8), (cx + 80, cy - 8)])
    xp.transformPop()
    circle(cx, cy, 100, color(1, 1, 1, 0.5))


def circle(x, y, r, c, n=64):
    xp.lineLoopWithWidth(c, 2.0, [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n))
                                  for i in range(n)])
'''

EXAMPLES["Airspeed gauge"] = '''\
# A gauge: a dataref, found once in enable(), read every frame in draw().
TITLE = "Airspeed"

LO, HI = 0, 200                  # knots
START, SWEEP = 225, 270          # degrees (clockwise from 12 o'clock): where LO is, and how far to HI


def enable():
    state.ref = xp.findDataRef("sim/flightmodel/position/indicated_airspeed")


def draw(windowID, refCon):
    w, h = size()
    cx, cy, r = w / 2, h / 2, min(w, h) / 2 - 20
    xp.polygon(BLACK, [(0, 0), (0, h), (w, h), (w, 0)])
    ias = (xp.getDataf(state.ref) or 0.0) if state.ref else 0.0
    ias = ias or (100 + 80 * math.sin(time.time() / 2))          # (no sim data: something to look at)
    for kt in range(LO, HI + 1, 10):                             # ticks; numbers every 20 kt
        a = angle(kt)
        long = kt % 20 == 0
        inner = r - (16 if long else 8)
        xp.linesWithWidth(WHITE, 2.0 if long else 1.0, [point(cx, cy, r, a), point(cx, cy, inner, a)])
        if long:
            x, y = point(cx, cy, r - 32, a)
            text(x, y - 5, str(kt), size=13, just="center")
    xp.transformPush()                                           # the needle: one polygon (pointing up), rotated
    xp.transformRotate(cx, cy, -angle(min(max(ias, LO), HI)))   # (transformRotate: positive is counterclockwise)
    xp.polygon(color(1.0, 0.6, 0.1), [(cx - 4, cy), (cx, cy + r - 12), (cx + 4, cy)])
    xp.transformPop()
    text(cx, cy - r / 2, f"{ias:3.0f} KT", size=18, just="center")


def angle(kt):
    return START + SWEEP * (kt - LO) / (HI - LO)


def point(cx, cy, r, a):                          # a: degrees clockwise from 12 o'clock
    rad = math.radians(a)
    return cx + r * math.sin(rad), cy + r * math.cos(rad)
'''

EXAMPLES["Primitives"] = '''\
# The drawing primitives: one color, or a color per vertex (the ...c calls: (x, y, color) vertices).
TITLE = "Primitives"


def draw(windowID, refCon):
    w, h = size()
    xp.polygon(color(0.12, 0.12, 0.14), [(0, 0), (0, h), (w, h), (w, 0)])
    red, green, blue, yellow = color(1, 0.3, 0.3), color(0.3, 1, 0.4), color(0.3, 0.5, 1), color(1, 0.9, 0.2)
    cell(0, 0, "lines", lambda x, y, s: xp.lines(red, [(x, y), (x + s, y + s), (x, y + s), (x + s, y)]))
    cell(1, 0, "lineStripWithWidth", lambda x, y, s: xp.lineStripWithWidth(
        green, 3.0, [(x, y), (x + s / 3, y + s), (x + 2 * s / 3, y), (x + s, y + s)]))
    cell(2, 0, "lineLoopStipple", lambda x, y, s: xp.lineLoopStipple(
        yellow, [(x, y), (x, y + s), (x + s, y + s), (x + s, y)], 6.0, 2.0))
    cell(0, 1, "polygon", lambda x, y, s: xp.polygon(blue, [(x, y), (x + s / 2, y + s), (x + s, y)]))
    cell(1, 1, "polygonc", lambda x, y, s: xp.polygonc(
        [(x, y, red), (x + s / 2, y + s, green), (x + s, y, blue)]))
    cell(2, 1, "quadstripc", lambda x, y, s: xp.quadstripc(
        [(x, y, red), (x, y + s, red), (x + s / 2, y, green), (x + s / 2, y + s, green),
         (x + s, y, blue), (x + s, y + s, blue)]))


def cell(col, row, label, fn, n=3):
    w, h = size()
    cw, ch = w / n, (h - 10) / 2
    x, y = col * cw, h - (row + 1) * ch
    pad = 24
    fn(x + pad, y + pad, min(cw, ch) - 2 * pad - 10)
    text(x + 8, y + ch - 16, label, size=12)
'''

EXAMPLES["Transforms & scissor"] = '''\
# Transforms (translate, rotate, scale: until the pop) and the scissor (drawing only inside a rectangle).
TITLE = "Transforms & scissor"


def draw(windowID, refCon):
    w, h = size()
    xp.polygon(color(0.1, 0.1, 0.12), [(0, 0), (0, h), (w, h), (w, 0)])
    t = time.time()
    for i in range(6):                                  # the same square, translated / rotated / scaled
        xp.transformPush()
        xp.transformTranslate(40 + i * (w - 80) / 5, h * 0.7)
        xp.transformRotate(0, 0, (t * 60 + i * 30) % 360)
        xp.transformScale(0.5 + i * 0.15, 0.5 + i * 0.15)
        xp.polygon(color(0.2 + i * 0.15, 0.5, 1 - i * 0.12), [(-20, -20), (-20, 20), (20, 20), (20, -20)])
        xp.transformPop()

    # the scissor: a big disc, drawn only inside a moving rectangle (outlined)
    sx = w / 2 + (w / 3) * math.sin(t)
    box = (int(sx - 70), int(h * 0.45), int(sx + 70), int(h * 0.05))         # left, top, right, bottom
    xp.scissorPush()
    xp.scissorSet(*box)
    xp.polygon(color(1, 0.6, 0.2), [(w / 2 + 120 * math.cos(a / 20), h * 0.25 + 120 * math.sin(a / 20))
                                    for a in range(126)])
    xp.scissorPop()
    xp.lineLoop(WHITE, [(box[0], box[3]), (box[0], box[1]), (box[2], box[1]), (box[2], box[3])])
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
    w, h = size()
    xp.polygon(color(0.1, 0.1, 0.12), [(0, 0), (0, h), (w, h), (w, 0)])
    text(20, h - 40, f"flight loop calls: {state.calls}", size=18)
    text(20, h - 70, "enable() created it; disable() destroys it:", size=13)
    text(20, h - 90, "apply again, or Reset state -- still one loop.", size=13)
'''

EXAMPLES["Method-style"] = '''\
# Method-style: enable / draw / disable written as they would be as methods of a plugin's class, so the code moves
# between the two almost unchanged. `self` is `state` (kept across applies): self.angle here is state.angle.
TITLE = "Method-style"


def enable(self):
    self.default(angle=0.0, speed=90.0)


def draw(self, windowID, refCon):
    w, h = size()
    xp.polygon(color(0.1, 0.1, 0.12), [(0, 0), (0, h), (w, h), (w, 0)])
    self.angle = (self.angle + self.speed / 60) % 360
    xp.transformPush()
    xp.transformRotate(w / 2, h / 2, self.angle)
    xp.polygon(color(1.0, 0.6, 0.2), [(w / 2 - 60, h / 2 - 60), (w / 2 - 60, h / 2 + 60),
                                      (w / 2 + 60, h / 2 + 60), (w / 2 + 60, h / 2 - 60)])
    xp.transformPop()
    text(10, h - 24, f"self.angle = {self.angle:5.1f}    (window {windowID})")


def disable(self):
    print(f"disable: angle {self.angle:.1f}")
'''

EXAMPLES["Errors and recovery"] = '''\
# What happens on errors:
#  - a syntax error, or an exception while the module runs: the last good code keeps running
#  - an exception in draw(): draw() pauses, the display shows the traceback (Apply, or Reset state, retries)
#  - a push without its pop (transformPush, scissorPush ...): popped after each draw(), with a warning
TITLE = "Errors and recovery"


def draw(windowID, refCon):
    w, h = size()
    xp.polygon(color(0.1, 0.1, 0.12), [(0, 0), (0, h), (w, h), (w, 0)])
    xp.transformPush()                       # never popped: recovered after draw() (see the output pane)
    xp.transformTranslate(20, h - 40)
    text(0, 0, "This transformPush() is never popped: it is recovered.")
    text(0, -24, "Uncomment the raise below, and apply.")
    # raise ValueError("raised on purpose -- fix it, then apply")
'''

DEFAULT_EXAMPLE = "Hello"

JUSTIFY = {"left": "JustLeft", "center": "JustCenter", "right": "JustRight"}


class CountingXP:
    """The `xp` the code sees: XPPython3's xp, except that the calls which push or begin something are
    counted (and their pops / ends), so what draw() leaves behind can be undone after it: recover()."""

    PAIRS = (("transformPush", "transformPop"), ("scissorPush", "scissorPop"),
             ("beginSetupStencilMask", "endSetupStencilMask"))

    def __init__(self) -> None:
        self.depth: dict[str, int] = {push: 0 for push, _ in self.PAIRS}
        self.retained = False                  # beginRetainedDrawing() without its endRetainedDrawing()
        self.stencil = False                   # useStencilMask() in effect

    def __getattr__(self, name: str) -> Any:
        return getattr(xp, name)

    def __dir__(self) -> list[str]:            # (completion: xp's names)
        return dir(xp)

    def transformPush(self) -> None:
        xp.transformPush()
        self.depth["transformPush"] += 1

    def transformPop(self) -> None:
        xp.transformPop()
        self.depth["transformPush"] -= 1

    def scissorPush(self) -> None:
        xp.scissorPush()
        self.depth["scissorPush"] += 1

    def scissorPop(self) -> None:
        xp.scissorPop()
        self.depth["scissorPush"] -= 1

    def beginSetupStencilMask(self, bits: int, mask: int) -> None:
        xp.beginSetupStencilMask(bits, mask)
        self.depth["beginSetupStencilMask"] += 1

    def endSetupStencilMask(self) -> None:
        xp.endSetupStencilMask()
        self.depth["beginSetupStencilMask"] -= 1

    def useStencilMask(self, bits: int, mask: int) -> None:
        xp.useStencilMask(bits, mask)
        self.stencil = True

    def clearStencilMask(self) -> None:
        xp.clearStencilMask()
        self.stencil = False

    def beginRetainedDrawing(self) -> None:
        xp.beginRetainedDrawing()
        self.retained = True

    def endRetainedDrawing(self) -> Any:
        self.retained = False
        return xp.endRetainedDrawing()

    def reset(self) -> None:
        """Before draw(): the counts start at zero."""
        for k in self.depth:
            self.depth[k] = 0
        self.retained = self.stencil = False

    def recover(self) -> list[str]:
        """After draw(): pop / end what it left pushed or begun -> what was unbalanced, for the warning."""
        unbalanced = []
        for push, pop in self.PAIRS:
            d = self.depth[push]
            if d:
                unbalanced.append(f"{push}/{pop} {d:+d}")
            for _ in range(max(d, 0)):
                getattr(xp, pop)()
            self.depth[push] = 0
        if self.retained:
            unbalanced.append("beginRetainedDrawing/endRetainedDrawing +1")
            drawing = xp.endRetainedDrawing()
            if drawing is not None:
                xp.destroyRetainedDrawing(drawing)
            self.retained = False
        if self.stencil:                       # (not an imbalance: the next draw starts without it)
            xp.clearStencilMask()
            self.stencil = False
        return unbalanced


class PanelCanvas(Canvas):
    """A Canvas whose display is an X-Plane panel graphics window: the code draws with XPLMPanelGraphics."""

    NAME = "Panel Canvas"
    TAG = "[PanelCanvas]"
    SLUG = "panel-canvas"
    SKETCH_SUBDIR = "XPPython3_PanelCanvas"
    SKETCH_ENV = "PANEL_CANVAS_DIR"
    EXAMPLES = EXAMPLES
    DEFAULT_EXAMPLE = DEFAULT_EXAMPLE
    UNBALANCED = "panel graphics push / pop calls"
    INJECTED = {"xp", "color", "text", "font", "size", "WHITE", "BLACK"}
    HINTS_NAMES = ("Both know the code's own names (`xp`, `color`, `text`, `size`, `state`, ...), what the running "
                   "code defines, and the names in the editor's text. `xp.` lists all of xp; the panel graphics "
                   "calls are the ones of XPLMPanelGraphics (`xp.lines`, `xp.polygon`, `xp.fontDrawString` ...).")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.xp = CountingXP()
        self.font: Any = None
        self.display_size = (0.0, 0.0)          # the display window's (width, height), as of its last draw
        try:
            self.font = xp.createFont(xp.CharSetASCII)
            if self.font is not None:
                xp.fontAddFace(self.font, ROBOTO)
        except Exception:  # pylint: disable=broad-except
            self.font = None                    # (no panel graphics fonts: text() draws nothing)
        self.white = xp.makeColor(1.0, 1.0, 1.0, 1.0)
        self.black = xp.makeColor(0.0, 0.0, 0.0, 1.0)
        super().__init__(*args, **kwargs)

    # ---- what the code sees -----------------------------------------------------------

    def namespace(self) -> dict:
        ns = super().namespace()
        ns.update({"xp": self.xp, "color": self.color, "text": self.text, "font": self.font,
                   "size": lambda: self.display_size, "WHITE": self.white, "BLACK": self.black})
        return ns

    @staticmethod
    def color(r: float, g: float, b: float, a: float = 1.0) -> int:
        """A packed color (xp.makeColor)."""
        return xp.makeColor(r, g, b, a)

    def text(self, x: float, y: float, s: str, color: Optional[int] = None, size: float = 14.0,
             just: Any = "left") -> None:
        """s at baseline (x, y), in `font`; just: "left", "center", "right" (or xp.JustLeft ...)."""
        if self.font is None:
            return
        j = getattr(xp, JUSTIFY[just]) if isinstance(just, str) else just
        xp.fontDrawString(self.font, self.white if color is None else color, size, x, y, str(s), j)

    # ---- the display window ---------------------------------------------------------

    def display_draw(self, windowID: Any = None, refCon: Any = None) -> None:
        geometry = xp.getWindowGeometry(windowID) if windowID is not None else None
        if not geometry:
            return
        left, top, right, bottom = geometry
        self.display_size = (float(right - left), float(top - bottom))
        xp.transformPush()                      # the code draws with (0, 0) at the window's bottom-left
        xp.transformTranslate(left, bottom)
        try:
            if self.draw_error is not None:
                self.draw_paused()
            elif self.draw_fn is None:
                self.text(10, self.display_size[1] - 24, "No code is running: apply some in the editor.")
            else:
                self.run_draw(windowID, refCon)
        finally:
            xp.transformPop()

    def run_draw(self, windowID: Any, refCon: Any) -> None:
        self.xp.reset()
        try:
            assert self.draw_fn is not None
            self.call_draw(windowID, refCon)
        except Exception as e:  # pylint: disable=broad-except
            text, line = self.user_traceback(e, self.running_file or "")
            self.draw_error = text
            self.draw_error_status = (f"draw() raised, line {line}: {type(e).__name__}: {e} -- paused\n{text}", line)
            self.set_error(*self.draw_error_status)
        finally:
            unbalanced = self.xp.recover()
            msg = ("draw() left unbalanced (recovered): " + ", ".join(unbalanced)) if unbalanced else None
            if msg != self.warning:             # (reported once per apply)
                self.warning = msg
                if msg:
                    self.print_(msg)

    def draw_paused(self) -> None:
        """draw() raised: the display says so, with the traceback (there are no buttons in a panel window:
        Apply, or Reset state, in the editor retries)."""
        w, h = self.display_size
        xp.polygon(xp.makeColor(0.12, 0.05, 0.05, 1.0), [(0, 0), (0, h), (w, h), (w, 0)])
        red = xp.makeColor(1.0, 0.42, 0.38, 1.0)
        self.text(10, h - 24, "draw() raised an exception: paused.", color=red, size=15)
        self.text(10, h - 46, "Fix the code and apply it -- or Apply, or Reset state, to retry.", size=13)
        y = h - 76
        for line in (self.draw_error or "").split("\n"):
            if y < 10:
                break
            self.text(10, y, line, size=12)
            y -= 16

    def cleanup(self) -> None:
        super().cleanup()
        if self.font is not None:
            try:
                xp.destroyFont(self.font)
            except Exception:  # pylint: disable=broad-except
                pass
            self.font = None
