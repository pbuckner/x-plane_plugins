"""Headless tests for ImGui-drawn mouse cursors (cursors=True) in xp_imgui. Run: python3 test_cursors.py"""
import struct
import unittest

import test_adapters as T
import imgui as pyimgui_mod

# Extra fake-xp functions xp_imgui.Window needs (the host-only tests did not).
XP = T.XP
GEOM = {"g": (100, 500, 400, 100)}        # left, top, right, bottom
MOUSE = {"pos": (200, 300)}
XP.findDataRef = lambda name: 1
XP.getDatavf = lambda ref, out, off, n: None
XP.getDatavi = lambda ref, out, off, n: None
XP.createWindowEx = lambda *a, **k: 7
XP.bringWindowToFront = lambda w: None
XP.destroyWindow = lambda w: None
XP.setWindowTitle = lambda w, t: None
XP.getWindowGeometry = lambda w: GEOM["g"]
XP.getMouseLocationGlobal = lambda: MOUSE["pos"]
XP.windowIsPoppedOut = lambda w: 0
XP.windowIsInVR = lambda w: 0
XP.hasKeyboardFocus = lambda w: 0
XP.isWindowInFront = lambda w: 1
XP.takeKeyboardFocus = lambda w: None

from XPPython3.xp_imgui.window import Window      # noqa: E402
from imgui_bundle import imgui as xp_imgui  # noqa: E402  (imgui-bundle's)

BINDINGS = {"pyimgui": pyimgui_mod, "bundle": xp_imgui}
FLT = 3.4e38


def vertices(win, n=5):
    """Vertex count of the last frame, and the raw (x,y,u,v) of every vertex."""
    verts = []

    def dc(v, i, c, indexSize=2):
        b = bytes(v)
        for k in range(len(b) // 20):
            verts.append(struct.unpack_from("<ffff", b, k * 20))
    XP.drawCalls = dc
    for _ in range(n):
        verts.clear()
        win.imguiDrawWindow(7, None)
    return list(verts)


def make(binding, draw=None, cursors=True, **kw):
    w = Window(left=100, top=500, right=400, bottom=100, visible=1, draw=draw or (lambda win, r: None),
               binding=binding, contentType=XP.WindowContentTypePanelGraphics, **kw)
    w.setCursorHandling(cursors)       # (no cursors= argument: on by default, switched with this)
    w.imguiDrawWindow(7, None)         # X-Plane draws a window before it sends it cursor events
    return w


class Base(unittest.TestCase):
    def setUp(self):
        GEOM["g"] = (100, 500, 400, 100)
        MOUSE["pos"] = (200, 300)
        XP.logs.clear()

    def each(self):
        for name in BINDINGS:
            with self.subTest(binding=name):
                GEOM["g"] = (100, 500, 400, 100)        # fresh fake sim for each binding
                MOUSE["pos"] = (200, 300)
                yield name


class TestCursorsOff(Base):
    """cursors=False: X-Plane's own cursor, as before cursors existed."""

    def test_on_by_default_like_flywithlua(self):
        for b in self.each():
            w = make(b)
            self.assertTrue(w.useCursors)                  # FlyWithLua's ImguiMouseCursors=1
            w.delete()
            w = make(b, cursors=False)                     # per window: there is no global switch
            self.assertFalse(w.useCursors)
            w.delete()

    def test_cursor_callback_always_default(self):
        for b in self.each():
            w = make(b, cursors=False)
            self.assertFalse(w.useCursors)
            for pos in ((200, 300), (50, 50), (101, 499)):
                self.assertEqual(w.imguiHandleCursor(7, *pos, None), XP.CursorDefault)
            w.delete()

    def test_no_software_cursor_when_off(self):
        for b in self.each():
            w = make(b, cursors=False)
            vertices(w)                                    # warm up
            w.imguiHandleCursor(7, 200, 300, None)
            off = len(vertices(w))
            self.assertFalse(w.io.mouse_draw_cursor)
            w.delete()
            w2 = make(b, cursors=True)
            vertices(w2)
            w2.imguiHandleCursor(7, 200, 300, None)
            on = len(vertices(w2))
            self.assertGreater(on, off, "cursors=True must add the cursor's vertices")
            w2.delete()


class TestCursorCallback(Base):
    def test_inside_hides_xplane_cursor_and_draws_imgui_cursor(self):
        for b in self.each():
            w = make(b, cursors=True)
            self.assertEqual(w.imguiHandleCursor(7, 200, 300, None), XP.CursorHidden)
            self.assertTrue(w.io.mouse_draw_cursor)
            w.delete()

    def test_outside_gives_cursor_back_and_clears_mouse(self):
        for b in self.each():
            w = make(b, cursors=True)
            w.imguiHandleCursor(7, 200, 300, None)
            self.assertEqual(w.imguiHandleCursor(7, 50, 300, None), XP.CursorDefault)   # left of the window
            self.assertFalse(w.io.mouse_draw_cursor)
            w.delete()

    def test_resize_band_defers_to_xplane(self):
        XP.WindowDecorationSelfDecoratedResizable = 2
        for b in self.each():
            w = make(b, cursors=True, decoration=XP.WindowDecorationSelfDecoratedResizable)
            self.assertEqual(w.imguiHandleCursor(7, 200, 300, None), XP.CursorHidden)       # content
            for pos in ((105, 300), (395, 300), (200, 497), (200, 105)):                    # the four borders
                self.assertEqual(w.imguiHandleCursor(7, *pos, None), XP.CursorDefault, pos)
                self.assertFalse(w.io.mouse_draw_cursor, pos)
            w.delete()

    def test_plain_decoration_has_no_resize_band(self):
        for b in self.each():
            w = make(b, cursors=True)                      # default decoration: XPLM draws it
            self.assertEqual(w.imguiHandleCursor(7, 105, 300, None), XP.CursorHidden)
            w.delete()

    def test_popped_out_has_no_resize_band(self):
        XP.WindowDecorationSelfDecoratedResizable = 2
        for b in self.each():
            w = make(b, cursors=True, decoration=XP.WindowDecorationSelfDecoratedResizable)
            XP.windowIsPoppedOut = lambda win: 1
            try:
                self.assertEqual(w.imguiHandleCursor(7, 105, 300, None), XP.CursorHidden)
            finally:
                XP.windowIsPoppedOut = lambda win: 0
            w.delete()


class TestAudit(Base):
    def test_mouse_leaving_removes_phantom_cursor(self):
        for b in self.each():
            w = make(b, cursors=True)
            vertices(w)
            w.imguiHandleCursor(7, 200, 300, None)
            inside = len(vertices(w))
            MOUSE["pos"] = (700, 300)                       # now well outside, and no cursor callbacks follow
            outside = len(vertices(w))
            self.assertLess(outside, inside, "software cursor must disappear when the mouse leaves")
            self.assertFalse(w.io.mouse_draw_cursor)
            w.delete()

    def test_audit_skipped_while_dragging(self):
        for b in self.each():
            w = make(b, cursors=True)
            w.imguiHandleCursor(7, 200, 300, None)
            vertices(w)
            w.setMouse(150, 150, down=True)
            MOUSE["pos"] = (700, 300)                       # dragged out of the window
            vertices(w)
            self.assertTrue(w.io.mouse_draw_cursor, "a drag leaving the window must not drop the mouse")
            w.delete()

    def test_audit_off_when_cursors_off(self):
        for b in self.each():
            w = make(b, cursors=False)
            called = []
            w.invalidateMouse = lambda: called.append(1)
            MOUSE["pos"] = (700, 300)
            vertices(w)
            self.assertEqual(called, [])
            w.delete()


class TestShapes(Base):
    def test_requested_cursor_shape_changes_the_drawn_cursor(self):
        """ImGui draws a different sprite (different UVs) for each requested cursor."""
        for name, mod in BINDINGS.items():
            with self.subTest(binding=name):
                shapes = {}
                for label, cur in (("arrow", "arrow"), ("hand", "hand"), ("text", "text_input")):
                    holder = {}

                    def draw(win, ref, mod=mod, cur=cur):
                        if name == "bundle":
                            mod.set_mouse_cursor(getattr(mod.MouseCursor_, cur))
                        else:
                            mod.set_mouse_cursor({"arrow": mod.MOUSE_CURSOR_ARROW, "hand": mod.MOUSE_CURSOR_HAND,
                                                  "text_input": mod.MOUSE_CURSOR_TEXT_INPUT}[cur])
                    w = make(name, draw=draw, cursors=True)
                    vertices(w)
                    w.imguiHandleCursor(7, 200, 300, None)
                    v = vertices(w)
                    shapes[label] = sorted({(round(u, 4), round(vv, 4)) for _, _, u, vv in v})
                    w.delete()
                self.assertNotEqual(shapes["arrow"], shapes["hand"])
                self.assertNotEqual(shapes["arrow"], shapes["text"])
                self.assertNotEqual(shapes["hand"], shapes["text"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
