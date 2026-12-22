"""Panel Canvas -- draw with X-Plane's panel graphics, live: edit the code, see the window change (part of I_PI_Devel).

The editor, toolbar and the rest are Canvas's (devel/canvas.py); this is what is panel graphics':

  * the display window is an X-Plane window of content type xp.WindowContentTypePanelGraphics: the code's
    draw(windowID, refCon) is its draw function, drawing with the XPLMPanelGraphics API -- xp.lines(), xp.polygon(), xp.quadstrip(),
    xp.fontDrawString(), the transform / scissor / stencil calls, texture atlases ... -- see the Examples menu
  * draw() draws with (0, 0) at the window's bottom-left, y up -- unless the code sets TRANSLATE = False: then
    in X-Plane's coordinates, as a plugin's draw callback does (the window is where xp.getWindowGeometry(windowID)
    says). SCALE = True keeps its coordinates those of a WIDTH x HEIGHT window however it is resized (see Canvas)
  * the code sees, besides Canvas's math, time, random, STATE, print, log:
        xp                    XPPython3's xp -- with pushes counted, so what draw() leaves pushed is popped after it
    and `STATE` starts with (again after Reset state):
        STATE.font            a panel graphics font (Roboto), for xp.fontDrawString() & co.
        STATE.WHITE, STATE.BLACK   packed colors (xp.makeColor)
  * what draw() leaves pushed or begun (transformPush, scissorPush, beginSetupStencilMask, beginRetainedDrawing)
    is popped / ended after it, and a stencil mask in use is cleared; an exception in draw() pauses it, the
    display showing the traceback (Apply, or Reset state, retries)

Open it from  XPPython3 > Devel > Panel Canvas  or the command XPPython3/devel/panel_canvas.
The windows are made by I_PI_Devel.py (or, without X-Plane, by tools/standalone.py panel-canvas,
whose stand-in for X-Plane draws the common calls with OpenGL). Its sketches (autosave.py, Open... / Save...)
and prefs.json are in Output/preferences/XPPython3_PanelCanvas. Log lines are tagged [PanelCanvas].
"""
from contextlib import contextmanager
from typing import Any, Iterator, Optional

from XPPython3 import xp

from .canvas import NO_IMGUI_HERE, ROBOTO, Canvas, ImguiSandbox, builtins_without_imgui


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

    # xp's context managers, on the counted calls above. (xp's own call XPLMPanelGraphics directly, so they
    # would not be counted -- and standalone.py's stand-in xp has only these calls, not the managers.)
    @contextmanager
    def transformContext(self) -> Iterator[None]:
        self.transformPush()
        try:
            yield
        finally:
            self.transformPop()

    @contextmanager
    def scissorContext(self) -> Iterator[None]:
        self.scissorPush()
        try:
            yield
        finally:
            self.scissorPop()

    @contextmanager
    def setupStencilMask(self, bits: int, mask: int) -> Iterator[None]:
        self.beginSetupStencilMask(bits, mask)
        try:
            yield
        finally:
            self.endSetupStencilMask()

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
    EXAMPLES_SUBDIR = "panel"         # the Examples menu: examples/panel/*.py
    HELP_URL = "https://xppython3.readthedocs.io/en/latest/development/modules/panelgraphics.html"
    UNBALANCED = "panel graphics push / pop calls"
    INJECTED = {"xp"}
    HINTS_NAMES = ""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.xp = CountingXP()
        self.imgui_sandbox = ImguiSandbox()     # draw()'s ImGui calls: harmless (see ImguiSandbox)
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
        ns["__builtins__"] = builtins_without_imgui()    # its display is no ImGui window: ImGui calls raise
        ns["xp"] = self.xp
        return ns

    def seed_state(self) -> None:
        self.state.font = self.font
        self.state.WHITE = self.white
        self.state.BLACK = self.black

    def text(self, x: float, y: float, s: str, color: Optional[int] = None, size: float = 14.0,
             just: Any = "left") -> None:
        """(Ours: the display's own messages.) s at baseline (x, y); just: "left", "center", "right"."""
        if self.font is None:
            return
        j = getattr(xp, JUSTIFY[just]) if isinstance(just, str) else just
        xp.fontDrawString(self.font, self.white if color is None else color, size, x, y, str(s), j)

    # ---- the display window ---------------------------------------------------------

    def display_draw(self, windowID: Any = None, refCon: Any = None) -> None:
        self.keep_aspect(windowID)                           # SCALE: WIDTH : HEIGHT, however it is resized
        geometry = xp.getWindowGeometry(windowID) if windowID is not None else None
        if not geometry:
            return
        left, top, right, bottom = geometry
        self.display_size = (float(right - left), float(top - bottom))
        if self.draw_fn is not None and self.draw_error is None:
            translate, scale = self.draw_transform(*self.display_size)
            if not translate and scale is None:
                self.run_draw(windowID, refCon)     # in X-Plane's coordinates, as a plugin's draw callback
                return
            xp.transformPush()                      # (xp's own: not counted as the code's -- see CountingXP)
            try:
                xp.transformTranslate(left, bottom)          # TRANSLATE: (0, 0) at the bottom-left ...
                if scale is not None:
                    xp.transformScale(*scale)                # SCALE: ... and a WIDTH x HEIGHT window's coordinates
                if not translate:
                    xp.transformTranslate(-left, -bottom)    # (SCALE alone: about the bottom-left corner)
                self.run_draw(windowID, refCon)
            finally:
                xp.transformPop()
            return
        xp.transformPush()                      # (ours: drawn with (0, 0) at the window's bottom-left)
        xp.transformTranslate(left, bottom)
        try:
            if self.draw_error is not None:
                self.draw_paused()
            else:
                self.text(10, self.display_size[1] - 24, "No code is running: apply some in the editor.")
        finally:
            xp.transformPop()

    def run_draw(self, windowID: Any, refCon: Any) -> None:
        self.xp.reset()
        try:
            assert self.draw_fn is not None
            with self.imgui_sandbox:
                self.call_draw(windowID, refCon)
            if self.imgui_sandbox.used:                       # (not through its own import: that raises)
                raise RuntimeError(f"draw() drew with ImGui, through code it calls -- {NO_IMGUI_HERE}")
        except Exception as e:  # pylint: disable=broad-except
            text, line = self.user_traceback(e, self.running_file or "")
            self.draw_error = text
            where = f", line {line}" if line is not None else ""
            self.draw_error_status = (f"draw() raised{where}: {type(e).__name__}: {e} -- paused\n{text}", line)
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
        self.imgui_sandbox.destroy()
        if self.font is not None:
            try:
                xp.destroyFont(self.font)
            except Exception:  # pylint: disable=broad-except
                pass
            self.font = None
