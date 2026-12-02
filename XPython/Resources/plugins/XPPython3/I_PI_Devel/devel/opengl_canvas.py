"""OpenGL Canvas -- draw with OpenGL, live: edit the code, see the window change (part of I_PI_Devel).

The editor, toolbar and the rest are Canvas's (devel/canvas.py); this is what is OpenGL's:

  * the display window is an X-Plane window of content type xp.WindowContentTypeOpenGL: the code's
    draw(windowID, refCon) is its draw function, drawing with OpenGL -- PyOpenGL's GL (legacy, immediate mode: glBegin / glVertex ...), and
    XPPython3's xpgl (lines, shapes, arcs, text, images, masks, transforms) -- see the Examples menu
  * in draw(), (0, 0) is the window's bottom-left corner, y up; size() is its (width, height)
  * the code sees, besides Canvas's math, time, random, state, print, log:
        xp                    XPPython3's xp (xp.setGraphicsState, xp.bindTexture2d ...)
        GL                    PyOpenGL's OpenGL.GL
        xpgl                  XPPython3's xpgl, and its Colors (a dict of (r, g, b) colors)
        text(x, y, s, color=Colors['white'], size=14, just="left")   a string at baseline (x, y), in Roboto
                              (xpgl.drawText); just "left" / "center" / "right"
        size()                the display window's (width, height)
  * what draw() leaves pushed (glPushMatrix -- modelview or projection --, glPushAttrib, glPushClientAttrib) is
    popped after it; a glBegin left open is ended, OpenGL errors cleared, and a stencil test or shader left on
    is turned off. An exception in draw() pauses it, the display showing the traceback (Apply, or Reset state,
    retries)

As in X-Plane plugins: set the drawing state with xp.setGraphicsState() (not glEnable / glDisable for what it
covers), and use xp.bindTexture2d() / xp.generateTextureNumbers() for textures.

Open it from  XPPython3 > Devel > OpenGL Canvas  or the command xppython3/devel/opengl_canvas.
The windows are made by I_PI_Devel.py (or, without X-Plane, by xp_imgui/tools/imgui_standalone.py opengl-canvas).
Its sketches (autosave.py, Open... / Save...) and prefs.json are in Output/preferences/XPPython3_OpenGLCanvas.
Log lines are tagged [OpenGLCanvas].
"""
import os
from typing import Any

import OpenGL.GL as GL

from XPPython3 import xp, xpgl
from XPPython3.xpgl import Colors

from .canvas import ROBOTO, Canvas

EXAMPLES: dict[str, str] = {}

EXAMPLES["Hello"] = '''\
# Edit this code, then press Ctrl+Enter (or Apply). With Auto-apply on, it re-runs as you type.
# draw(windowID, refCon) is the display window's draw function: it is called every frame (with the window's ID, and
# refCon -- as any X-Plane window draw callback is: the two parameters are required, even if unused), drawing with
# OpenGL (GL, xpgl).
# (0, 0) is the window's bottom-left corner, y up; size() is its (width, height).
TITLE = "Hello, OpenGL Canvas"


def enable():
    state.default(speed=1.0)


def draw(windowID, refCon):
    w, h = size()
    xpgl.drawRectangle(0, 0, w, h, color=(0.08, 0.10, 0.14))              # the background
    text(w / 2, h - 40, "Hello, OpenGL Canvas", size=24, just="center")

    # a spinning bar: OpenGL's matrix stack -- push, translate / rotate, draw, pop
    cx, cy = w / 2, h / 2 - 20
    GL.glPushMatrix()
    GL.glTranslatef(cx, cy, 0)
    GL.glRotatef((time.time() * 90 * state.speed) % 360, 0, 0, 1)
    xpgl.drawRectangle(-80, -8, 160, 16, color=Colors["cyan"])
    GL.glPopMatrix()
    xpgl.drawCircle(cx, cy, 100, thickness=2, num_vertices=64, color=(0.7, 0.7, 0.7))
'''

EXAMPLES["Raw OpenGL"] = '''\
# Immediate-mode OpenGL: glBegin / glColor / glVertex / glEnd. Set the state with xp.setGraphicsState()
# (fog, texture units, lighting, alpha testing, alpha blending, depth testing, depth writing), as in plugins.
TITLE = "Raw OpenGL"


def draw(windowID, refCon):
    w, h = size()
    xp.setGraphicsState(0, 0, 0, 0, 1, 0, 0)          # no textures; alpha blending on
    GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)

    GL.glBegin(GL.GL_TRIANGLES)                        # a triangle, a color per corner
    GL.glColor4f(1, 0.3, 0.3, 1); GL.glVertex2f(w * 0.15, h * 0.2)
    GL.glColor4f(0.3, 1, 0.4, 1); GL.glVertex2f(w * 0.5, h * 0.85)
    GL.glColor4f(0.3, 0.5, 1, 1); GL.glVertex2f(w * 0.85, h * 0.2)
    GL.glEnd()

    GL.glLineWidth(3)                                  # a pulsing outline
    a = 0.5 + 0.5 * math.sin(time.time() * 3)
    GL.glColor4f(1, 1, 1, a)
    GL.glBegin(GL.GL_LINE_LOOP)
    for x, y in ((0.1, 0.1), (0.1, 0.9), (0.9, 0.9), (0.9, 0.1)):
        GL.glVertex2f(w * x, h * y)
    GL.glEnd()
    GL.glLineWidth(1)
'''

EXAMPLES["Airspeed gauge"] = '''\
# A gauge with xpgl: arcs, lines and text; a dataref found once in enable(), read every frame in draw().
TITLE = "Airspeed"

LO, HI = 0, 200                  # knots
START, SWEEP = 225, 270          # degrees (clockwise from 12 o'clock): where LO is, and how far to HI


def enable():
    state.ref = xp.findDataRef("sim/flightmodel/position/indicated_airspeed")


def draw(windowID, refCon):
    w, h = size()
    cx, cy, r = w / 2, h / 2, min(w, h) / 2 - 20
    xpgl.drawRectangle(0, 0, w, h, color=Colors["black"])
    # the green arc, 60-140 kt (xpgl's angles: degrees counterclockwise from 3 o'clock)
    xpgl.drawArc(cx, cy, r - 6, r, xpgl_angle(140), angle(140) - angle(60), color=(0.2, 0.8, 0.3))
    ias = (xp.getDataf(state.ref) or 0.0) if state.ref else 0.0
    ias = ias or (100 + 80 * math.sin(time.time() / 2))          # (no sim data: something to look at)
    for kt in range(LO, HI + 1, 10):                             # ticks; numbers every 20 kt
        long = kt % 20 == 0
        x1, y1 = point(cx, cy, r, angle(kt))
        x2, y2 = point(cx, cy, r - (16 if long else 8), angle(kt))
        xpgl.drawLine(x1, y1, x2, y2, thickness=2 if long else 1)
        if long:
            x, y = point(cx, cy, r - 32, angle(kt))
            text(x, y - 5, str(kt), size=13, just="center")
    GL.glPushMatrix()                                            # the needle (pointing up), rotated
    GL.glTranslatef(cx, cy, 0)
    GL.glRotatef(-angle(min(max(ias, LO), HI)), 0, 0, 1)         # (glRotatef: positive is counterclockwise)
    xpgl.drawTriangle(-4, 0, 0, r - 12, 4, 0, color=(1.0, 0.6, 0.1))
    GL.glPopMatrix()
    text(cx, cy - r / 2, f"{ias:3.0f} KT", size=18, just="center")


def angle(kt):                                   # clockwise from 12 o'clock
    return START + SWEEP * (kt - LO) / (HI - LO)


def xpgl_angle(kt):                              # counterclockwise from 3 o'clock, 0 to 360 (drawArc's start
    return (90 - angle(kt)) % 360                #  must not be negative: it wraps only that one)


def point(cx, cy, r, a):
    rad = math.radians(a)
    return cx + r * math.sin(rad), cy + r * math.cos(rad)
'''

EXAMPLES["Image & mask"] = '''\
# xpgl images and masks: a texture, loaded once in enable(); a stencil mask clips what is drawn under it.
TITLE = "Image & mask"

LOGO = os.path.join(xp.getSystemPath(), "Resources", "plugins", "XPPython3", "xppython3.png")


def enable():
    state.logo = xpgl.loadImage(LOGO) if os.path.exists(LOGO) else None


def draw(windowID, refCon):
    w, h = size()
    xpgl.drawRectangle(0, 0, w, h, color=(0.1, 0.1, 0.12))
    t = time.time()
    with xpgl.maskContext():                      # the mask: a triangle ...
        xpgl.drawTriangle(w / 2, h - 30, w - 40, 40, 40, 40)
        xpgl.drawUnderMask(stencil=True)          # ... and only inside it: a moving disc
        xpgl.drawCircle(w / 2 + 120 * math.sin(t), h / 2, 110, isFilled=True, color=Colors["orange"])
    if state.logo is not None:                    # the image, bouncing along the bottom
        x = (w - 120) * (0.5 + 0.5 * math.sin(t * 0.7))
        xpgl.drawTexture(state.logo, x, 10, 120, 120)
    text(10, h - 20, "xpgl.maskContext() / drawUnderMask()", size=12)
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
    xpgl.drawRectangle(0, 0, w, h, color=(0.1, 0.1, 0.12))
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
    xpgl.drawRectangle(0, 0, w, h, color=(0.1, 0.1, 0.12))
    self.angle = (self.angle + self.speed / 60) % 360
    GL.glPushMatrix()
    GL.glTranslatef(w / 2, h / 2, 0)
    GL.glRotatef(self.angle, 0, 0, 1)
    xpgl.drawRectangle(-60, -60, 120, 120, color=Colors["orange"])
    GL.glPopMatrix()
    text(10, h - 24, f"self.angle = {self.angle:5.1f}    (window {windowID})")


def disable(self):
    print(f"disable: angle {self.angle:.1f}")
'''

EXAMPLES["Errors and recovery"] = '''\
# What happens on errors:
#  - a syntax error, or an exception while the module runs: the last good code keeps running
#  - an exception in draw(): draw() pauses, the display shows the traceback (Apply, or Reset state, retries)
#  - a push without its pop (glPushMatrix, glPushAttrib ...): popped after each draw(), with a warning
TITLE = "Errors and recovery"


def draw(windowID, refCon):
    w, h = size()
    xpgl.drawRectangle(0, 0, w, h, color=(0.1, 0.1, 0.12))
    GL.glPushMatrix()                        # never popped: recovered after draw() (see the output pane)
    GL.glTranslatef(20, h - 40, 0)
    text(0, 0, "This glPushMatrix() is never popped: it is recovered.")
    text(0, -24, "Uncomment the raise below, and apply.")
    # raise ValueError("raised on purpose -- fix it, then apply")
'''

DEFAULT_EXAMPLE = "Hello"

ALIGN = {"left": "L", "center": "C", "right": "R"}

# OpenGL stacks draw() may leave pushed: (depth query, how to pop one, its name in the warning)
STACKS = ((GL.GL_MODELVIEW_STACK_DEPTH, lambda: (GL.glMatrixMode(GL.GL_MODELVIEW), GL.glPopMatrix()),
           "glPushMatrix/glPopMatrix (modelview)"),
          (GL.GL_PROJECTION_STACK_DEPTH, lambda: (GL.glMatrixMode(GL.GL_PROJECTION), GL.glPopMatrix()),
           "glPushMatrix/glPopMatrix (projection)"),
          (GL.GL_ATTRIB_STACK_DEPTH, GL.glPopAttrib, "glPushAttrib/glPopAttrib"),
          (GL.GL_CLIENT_ATTRIB_STACK_DEPTH, GL.glPopClientAttrib, "glPushClientAttrib/glPopClientAttrib"))


def depths() -> list[int]:
    return [int(GL.glGetIntegerv(query)) for query, _pop, _name in STACKS]


def clear_gl_errors() -> None:
    for _ in range(16):
        if GL.glGetError() == GL.GL_NO_ERROR:
            break


class OpenGLCanvas(Canvas):
    """A Canvas whose display is an X-Plane OpenGL window: the code draws with OpenGL (GL, xpgl)."""

    NAME = "OpenGL Canvas"
    TAG = "[OpenGLCanvas]"
    SLUG = "opengl-canvas"
    SKETCH_SUBDIR = "XPPython3_OpenGLCanvas"
    SKETCH_ENV = "OPENGL_CANVAS_DIR"
    EXAMPLES = EXAMPLES
    DEFAULT_EXAMPLE = DEFAULT_EXAMPLE
    UNBALANCED = "OpenGL push / pop calls"
    INJECTED = {"xp", "GL", "xpgl", "Colors", "text", "size", "os"}
    HINTS_NAMES = ("Both know the code's own names (`xp`, `GL`, `xpgl`, `text`, `size`, `state`, ...), what the "
                   "running code defines, and the names in the editor's text. `GL.` lists all of PyOpenGL's GL; "
                   "`xpgl.` XPPython3's drawing helpers (`xpgl.drawLine`, `xpgl.drawCircle`, `xpgl.drawText` ...).")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.fonts: dict[float, Any] = {}       # size -> xpgl font (made in the display's GL context, on first use)
        self.font_failed = False
        self.display_size = (0.0, 0.0)          # the display window's (width, height), as of its last draw
        super().__init__(*args, **kwargs)

    # ---- what the code sees -----------------------------------------------------------

    def namespace(self) -> dict:
        ns = super().namespace()
        ns.update({"xp": xp, "GL": GL, "xpgl": xpgl, "Colors": Colors, "text": self.text, "os": os,
                   "size": lambda: self.display_size})
        return ns

    def font(self, size: float) -> Any:
        if self.font_failed:
            return None
        size = round(size)
        if size not in self.fonts:
            try:
                self.fonts[size] = xpgl.loadFont(ROBOTO, size)
            except Exception as e:  # pylint: disable=broad-except
                self.font_failed = True             # (e.g. no freetype: no text, once reported)
                self.print_(f"text() not available: {type(e).__name__}: {e}")
                return None
        return self.fonts[size]

    def text(self, x: float, y: float, s: str, color: Any = None, size: float = 14.0, just: str = "left") -> None:
        """s at baseline (x, y), in Roboto (xpgl.drawText); just: "left", "center", "right"."""
        f = self.font(size)
        if f is not None:
            xpgl.drawText(f, x, y, str(s), ALIGN.get(just, "L"), Colors["white"] if color is None else color)

    # ---- the display window ---------------------------------------------------------

    def display_draw(self, windowID: Any = None, refCon: Any = None) -> None:
        geometry = xp.getWindowGeometry(windowID) if windowID is not None else None
        if not geometry:
            return
        left, top, right, bottom = geometry
        self.display_size = (float(right - left), float(top - bottom))
        xp.setGraphicsState(0, 0, 0, 0, 1, 0, 0)             # a known state: no textures, alpha blending
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPushMatrix()                                    # the code draws with (0, 0) at the bottom-left
        GL.glTranslatef(left, bottom, 0)
        try:
            if self.draw_error is not None:
                self.draw_paused()
            elif self.draw_fn is None:
                self.text(10, self.display_size[1] - 24, "No code is running: apply some in the editor.")
            else:
                self.run_draw(windowID, refCon)
        finally:
            GL.glMatrixMode(GL.GL_MODELVIEW)
            GL.glPopMatrix()

    def run_draw(self, windowID: Any, refCon: Any) -> None:
        before = depths()
        stencil = GL.glIsEnabled(GL.GL_STENCIL_TEST)
        try:
            assert self.draw_fn is not None
            self.call_draw(windowID, refCon)
        except Exception as e:  # pylint: disable=broad-except
            try:
                GL.glEnd()                                   # (a glBegin left open by the exception; else an error)
            except Exception:  # pylint: disable=broad-except
                pass
            text, line = self.user_traceback(e, self.running_file or "")
            self.draw_error = text
            self.draw_error_status = (f"draw() raised, line {line}: {type(e).__name__}: {e} -- paused\n{text}", line)
            self.set_error(*self.draw_error_status)
        finally:
            self.recover(before, stencil)

    def recover(self, before: list[int], stencil: Any) -> None:
        """Pop what draw() left pushed (reported once per apply), and put back what it left on."""
        clear_gl_errors()
        unbalanced = []
        for (_query, pop, name), was, now in zip(STACKS, before, depths()):
            if now != was:
                unbalanced.append(f"{name} {now - was:+d}")
            for _ in range(max(now - was, 0)):
                pop()
        GL.glMatrixMode(GL.GL_MODELVIEW)
        if not stencil and GL.glIsEnabled(GL.GL_STENCIL_TEST):
            GL.glDisable(GL.GL_STENCIL_TEST)
            GL.glColorMask(1, 1, 1, 1)
        GL.glUseProgram(0)
        xp.bindTexture2d(0, 0)
        clear_gl_errors()
        msg = ("draw() left unbalanced (recovered): " + ", ".join(unbalanced)) if unbalanced else None
        if msg != self.warning:
            self.warning = msg
            if msg:
                self.print_(msg)

    def draw_paused(self) -> None:
        """draw() raised: the display says so, with the traceback (Apply, or Reset state, retries)."""
        w, h = self.display_size
        xpgl.drawRectangle(0, 0, w, h, color=(0.12, 0.05, 0.05))
        self.text(10, h - 24, "draw() raised an exception: paused.", color=(1.0, 0.42, 0.38), size=15)
        self.text(10, h - 46, "Fix the code and apply it -- or Apply, or Reset state, to retry.", size=13)
        y = h - 76
        for line in (self.draw_error or "").split("\n"):
            if y < 10:
                break
            self.text(10, y, line, size=12)
            y -= 16

    def cleanup(self) -> None:
        super().cleanup()
        self.fonts.clear()
