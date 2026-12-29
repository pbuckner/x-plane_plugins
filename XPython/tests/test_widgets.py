"""Headless tests of some imgee widgets (sliders, toggles, popups, wheel helpers, copy buttons), on XPPython3's ImGui
(imgui-bundle's). Run: python3 test_widgets.py

The other test files use this module's fake xp (with a screen and a window geometry), Big host, frames() and click()."""
import os
import unittest

import test_adapters as T
from imgui_bundle import imgui                                    # XPPython3's ImGui (imgui-bundle's)

XP = T.XP
XP.getSystemPath = lambda: T.XPLANE + os.sep
GEOM = {"g": (100, 700, 960, 80)}
XP.getWindowGeometry = lambda w: GEOM["g"]
XP.setWindowGeometry = lambda w, l, t, r, b: GEOM.update(g=(l, t, r, b))
XP.getScreenSize = lambda: (1920, 1080)
import imgee  # noqa: E402  (needs the fake xp above)

BINDING = "bundle"


class Big(T.TestHost):
    def displaySize(self): return 860.0, 620.0


def frames(h, n=4, mouse=None):
    for _ in range(n):
        if mouse:
            h.setMouse(*mouse)
        h.drawFrame()
        assert not h.stop, T.XP.logs[-1:]


def click(h, x, y):
    """Press and release at (x, y); the host latches the release, so ImGui sees the click a frame later."""
    h.setMouse(x, y, True); h.drawFrame()
    h.setMouse(x, y, False); h.drawFrame()
    h.setMouse(x, y); h.drawFrame()


class TestWidgets(unittest.TestCase):
    """By behavior."""

    def test_copy_last_item_button_falls_back_when_the_field_is_not_focused(self):
        got = {}

        def draw():
            imgui.set_cursor_pos(imgui.ImVec2(10, 10))
            imgui.input_text("##f", "field text")
            imgui.same_line()
            p = imgui.get_cursor_pos()
            got["pos"] = (p.x + 8, p.y + 8)
            if imgee.copy_last_item_button("##c", "FALLBACK"):
                got["clicked"] = True
        h = Big(draw, BINDING)
        frames(h, 3)
        click(h, *got["pos"])
        imgui.set_current_context(h.imgui_context)
        self.assertTrue(got.get("clicked"))
        self.assertEqual(imgui.get_clipboard_text(), "FALLBACK")     # never focused: ImGui has no text for it
        h.deleteHost()

    def test_dynamic_cursors_switch(self):
        try:
            imgee.set_dynamic_cursors_enabled(False)
            self.assertFalse(imgee.get_dynamic_cursors_enabled())
            imgee.set_dynamic_cursors_enabled()
            self.assertTrue(imgee.get_dynamic_cursors_enabled())
        finally:
            imgee.set_dynamic_cursors_enabled(True)

    def test_percent_and_reset_sliders_round_trip(self):
        res = {}

        def draw():
            res["p"] = imgee.slider_percent("P", 0.4)
            res["s"] = imgee.slider("S", 0.7, -1.0, 1.0, 0.0)
        h = Big(draw, BINDING)
        frames(h, 4)
        self.assertFalse(res["p"][0])
        self.assertAlmostEqual(res["p"][1], 0.4, places=5)
        self.assertFalse(res["s"][0])
        self.assertAlmostEqual(res["s"][1], 0.7, places=5)
        h.deleteHost()

    def test_wheel_helpers(self):
        got = {"a": [], "c": []}

        def draw():
            imgui.button("A", imgui.ImVec2(100, 30))
            got["a"].append(imgee.adjust_item_on_mouse_wheel(121.5, 118.0, 136.975, 0.025))
            imgui.button("C", imgui.ImVec2(100, 30))                 # a second item: the first one consumes the wheel
            got["c"].append(imgee.cycle_item_on_mouse_wheel(1, 5, True))
        h = Big(draw, BINDING)
        for _ in range(3):
            h.setMouse(30, 20); h.drawFrame()
        h.addWheel(0, 1)
        for _ in range(3):
            h.setMouse(30, 20); h.drawFrame()                        # over A (ImGui may deliver the wheel a frame late)
        self.assertIn(True, [c for c, _ in got["a"]])
        self.assertAlmostEqual([v for c, v in got["a"] if c][0], 121.525, places=3)
        self.assertNotIn(True, [c for c, _ in got["c"]], "C is not under the mouse")
        h.deleteHost()

    def test_toggle_button_turns_on_with_a_click(self):
        st = {"v": False}

        def draw():
            imgui.set_cursor_pos(imgui.ImVec2(10, 10))
            c, nv = imgee.toggle_button("Switch", st["v"])
            if c:
                st["v"] = nv
        h = Big(draw, BINDING)
        for _ in range(3):
            h.setMouse(14, 18); h.drawFrame()
        click(h, 14, 18)
        self.assertTrue(st["v"], "a click on the switch turns it on")
        h.deleteHost()

    def test_clicking_the_opener_again_closes_the_popup(self):
        st = {}

        def draw():
            imgui.set_cursor_pos(imgui.ImVec2(20, 20))
            if imgui.button("Opener", imgui.ImVec2(120, 30)):
                imgee.open_popup_at_item("##P", imgee.PopupAnchor.below_item)
            if imgee.begin_anchored_popup("##P"):
                imgui.text("item")
                imgui.end_popup()
            st["open"] = imgui.is_popup_open("##P")
        h = Big(draw, BINDING)
        for _ in range(2):
            h.setMouse(40, 30); h.drawFrame()
        seen = []
        for _ in range(3):
            click(h, 40, 30); h.drawFrame()
            seen.append(st["open"])
        self.assertEqual(seen, [True, False, True])                  # open, closed (not re-opened), open
        h.deleteHost()

    def test_popup_opens_above_its_opener(self):
        pos = {}

        def draw():
            imgui.set_cursor_pos(imgui.ImVec2(200, 300))
            imgui.button("Opener", imgui.ImVec2(120, 30))
            if pos.get("open") == 1:
                imgee.open_popup_at_item("##P", imgee.PopupAnchor.above_item, imgee.PopupAlign.left)
                pos["open"] = 2
            if imgee.begin_anchored_popup("##P"):
                imgui.text("popup body text")
                p, sz = imgui.get_window_pos(), imgui.get_window_size()
                pos["win"] = (p.x, p.y, sz.x, sz.y)
                imgui.end_popup()
            # (inside the frame: ImGee's C++ needs a current window -- outside one, this would crash, not raise)
            pos["size"] = imgee.get_last_popup_size("##P")
        h = Big(draw, BINDING)
        frames(h, 3)
        pos["open"] = 1
        frames(h, 5)
        x, y, w, hh = pos["win"]
        self.assertAlmostEqual(y + hh, 300 + 8, delta=20)            # bottom edge at the opener's top
        self.assertGreater(pos["size"][1], 0)
        h.deleteHost()


if __name__ == "__main__":
    unittest.main(verbosity=2)
