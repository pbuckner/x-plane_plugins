"""OpenGL Canvas -- draw with OpenGL, live: edit the code, see the window change (part of I_PI_Devel).

The editor, toolbar and the rest are Canvas's (devel/canvas.py); this is what is OpenGL's:

  * the display window is an X-Plane window of content type xp.WindowContentTypeOpenGL: the code's
    draw(windowID, refCon) is its draw function, drawing with OpenGL -- PyOpenGL's GL (legacy, immediate mode: glBegin / glVertex ...), and
    XPPython3's xpgl (lines, shapes, arcs, text, images, masks, transforms) -- see the Examples menu
  * draw() draws with (0, 0) at the window's bottom-left, y up -- unless the code sets TRANSLATE = False: then
    in X-Plane's coordinates, as a plugin's draw callback does (the window is where xp.getWindowGeometry(windowID)
    says). SCALE = True keeps its coordinates those of a WIDTH x HEIGHT window however it is resized (see Canvas)
  * the code sees, besides Canvas's math, time, random, STATE, print, log:
        xp                    XPPython3's xp (xp.setGraphicsState, xp.bindTexture2d ...)
        GL                    PyOpenGL's OpenGL.GL
        xpgl                  XPPython3's xpgl, and its Colors (a dict of (r, g, b) colors)
    and `STATE` starts with (again after Reset state):
        STATE.font            an xpgl font (Roboto, 14 px), for xpgl.drawText() -- loaded in the display's
                              OpenGL context: None until the display first draws
        STATE.WHITE, STATE.BLACK   colors (Colors["white"], Colors["black"])
  * what draw() leaves pushed (glPushMatrix -- modelview or projection --, glPushAttrib, glPushClientAttrib) is
    popped after it; a glBegin left open is ended, OpenGL errors cleared, and a stencil test or shader left on
    is turned off. An exception in draw() pauses it, the display showing the traceback (Apply, or Reset state,
    retries)

As in X-Plane plugins: set the drawing state with xp.setGraphicsState() (not glEnable / glDisable for what it
covers), and use xp.bindTexture2d() / xp.generateTextureNumbers() for textures.

Open it from  XPPython3 > Devel > OpenGL Canvas  or the command XPPython3/devel/opengl_canvas.
The windows are made by I_PI_Devel.py (or, without X-Plane, by tools/standalone.py opengl-canvas).
Its sketches (autosave.py, Open... / Save...) and prefs.json are in Output/preferences/XPPython3_OpenGLCanvas.
Log lines are tagged [OpenGLCanvas].
"""
import os
from typing import Any

import OpenGL.GL as GL

from XPPython3 import xp, xpgl
from XPPython3.xpgl import Colors

from .canvas import NO_IMGUI_HERE, ROBOTO, Canvas, ImguiSandbox, builtins_without_imgui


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


STATE_FONT_SIZE = 14             # STATE.font's size (px)

class OpenGLCanvas(Canvas):
    """A Canvas whose display is an X-Plane OpenGL window: the code draws with OpenGL (GL, xpgl)."""

    NAME = "OpenGL Canvas"
    TAG = "[OpenGLCanvas]"
    SLUG = "opengl-canvas"
    SKETCH_SUBDIR = "XPPython3_OpenGLCanvas"
    SKETCH_ENV = "OPENGL_CANVAS_DIR"
    EXAMPLES_SUBDIR = "opengl"         # the Examples menu: examples/opengl/*.py
    # TODO: update this Help URL -- a placeholder until the OpenGL Canvas has its own page in the docs
    HELP_URL = "https://xppython3.readthedocs.io/en/latest/development/opengl.html"
    UNBALANCED = "OpenGL push / pop calls"
    INJECTED = {"xp", "GL", "xpgl", "Colors", "os"}
    HINTS_NAMES = ""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.fonts: dict[float, Any] = {}       # size -> xpgl font (made in the display's GL context, on first use)
        self.font_failed = False
        self.display_size = (0.0, 0.0)          # the display window's (width, height), as of its last draw
        self.imgui_sandbox = ImguiSandbox()     # draw()'s ImGui calls: harmless (see ImguiSandbox)
        super().__init__(*args, **kwargs)

    # ---- what the code sees -----------------------------------------------------------

    def namespace(self) -> dict:
        ns = super().namespace()
        ns["__builtins__"] = builtins_without_imgui()    # its display is no ImGui window: ImGui calls raise
        ns.update({"xp": xp, "GL": GL, "xpgl": xpgl, "Colors": Colors, "os": os})
        return ns

    def seed_state(self) -> None:
        self.state.font = self.fonts.get(STATE_FONT_SIZE)   # (None until the display has drawn: see display_draw)
        self.state.WHITE = Colors["white"]
        self.state.BLACK = Colors["black"]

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
        """(Ours: the display's own messages.) s at baseline (x, y), in Roboto; just: "left", "center", "right"."""
        f = self.font(size)
        if f is not None:
            xpgl.drawText(f, x, y, str(s), ALIGN.get(just, "L"), Colors["white"] if color is None else color)

    # ---- the display window ---------------------------------------------------------

    def display_draw(self, windowID: Any = None, refCon: Any = None) -> None:
        self.keep_aspect(windowID)                           # SCALE: WIDTH : HEIGHT, however it is resized
        geometry = xp.getWindowGeometry(windowID) if windowID is not None else None
        if not geometry:
            return
        left, top, right, bottom = geometry
        self.display_size = (float(right - left), float(top - bottom))
        xp.setGraphicsState(0, 0, 0, 0, 1, 0, 0)             # a known state: no textures, alpha blending
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPushMatrix()                                    # (X-Plane's matrix back after it, whatever draw() did)
        try:
            if self.draw_fn is not None and self.draw_error is None:
                if getattr(self.state, "font", None) is None:      # STATE.font: made here, in the display's context
                    self.state.font = self.font(STATE_FONT_SIZE)
                translate, scale = self.draw_transform(*self.display_size)
                if translate or scale is not None:
                    GL.glTranslatef(left, bottom, 0)             # TRANSLATE: (0, 0) at the bottom-left ...
                    if scale is not None:
                        GL.glScalef(scale[0], scale[1], 1)       # SCALE: ... and a WIDTH x HEIGHT window's coordinates
                    if not translate:
                        GL.glTranslatef(-left, -bottom, 0)       # (SCALE alone: about the bottom-left corner)
                self.run_draw(windowID, refCon)              # (else in X-Plane's coordinates, as a plugin's)
            else:
                GL.glTranslatef(left, bottom, 0)             # (ours: drawn with (0, 0) at the window's bottom-left)
                if self.draw_error is not None:
                    self.draw_paused()
                else:
                    self.text(10, self.display_size[1] - 24, "No code is running: apply some in the editor.")
        finally:
            GL.glMatrixMode(GL.GL_MODELVIEW)
            GL.glPopMatrix()

    def run_draw(self, windowID: Any, refCon: Any) -> None:
        before = depths()
        stencil = GL.glIsEnabled(GL.GL_STENCIL_TEST)
        try:
            assert self.draw_fn is not None
            with self.imgui_sandbox:
                self.call_draw(windowID, refCon)
            if self.imgui_sandbox.used:                       # (not through its own import: that raises)
                raise RuntimeError(f"draw() drew with ImGui, through code it calls -- {NO_IMGUI_HERE}")
        except Exception as e:  # pylint: disable=broad-except
            try:
                GL.glEnd()                                   # (a glBegin left open by the exception; else an error)
            except Exception:  # pylint: disable=broad-except
                pass
            text, line = self.user_traceback(e, self.running_file or "")
            self.draw_error = text
            where = f", line {line}" if line is not None else ""
            self.draw_error_status = (f"draw() raised{where}: {type(e).__name__}: {e} -- paused\n{text}", line)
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
        self.imgui_sandbox.destroy()
        self.fonts.clear()
