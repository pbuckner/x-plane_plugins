"""Headless tests for xp_imgui.Window.setOnClose() / setVisible(). Run: python3 test_window_close.py"""
import unittest

import test_cursors as TC                        # fake xp with what Window needs
from imgui_bundle import imgui             # XPPython3's ImGui (imgui-bundle's) (binding= the module itself)

XP = TC.XP
Window = TC.Window


class FakeLoops:
    """Flight loops and window visibility, driven by hand: tick() runs every scheduled loop once."""
    def __init__(self):
        self.loops = {}          # id -> [callback, interval]
        self.destroyed = []
        self.visible = {}
        self.next_id = 1000
        self.in_callback = None
        XP.createFlightLoop = self.create
        XP.scheduleFlightLoop = self.schedule
        XP.destroyFlightLoop = self.destroy
        XP.getWindowIsVisible = lambda w: self.visible.get(w, 1)
        XP.setWindowIsVisible = lambda w, v=1: self.visible.__setitem__(w, v)

    def create(self, cb, phase=0, refCon=None):
        self.next_id += 1
        self.loops[self.next_id] = [cb, 0]
        return self.next_id

    def schedule(self, lid, interval, relativeToNow=1):
        self.loops[lid][1] = interval

    def destroy(self, lid):
        assert lid != self.in_callback, "flight loop destroyed from inside its own callback"
        assert lid in self.loops, "destroying an unknown flight loop"
        del self.loops[lid]
        self.destroyed.append(lid)

    def tick(self):
        for lid, (cb, interval) in list(self.loops.items()):
            if interval and lid in self.loops:
                self.in_callback = lid
                try:
                    self.loops[lid][1] = cb(0.016, 1.0, 1, None)
                finally:
                    self.in_callback = None

    def scheduled(self):
        return [lid for lid, (_, i) in self.loops.items() if i]


class TestOnClose(unittest.TestCase):
    def setUp(self):
        self.fx = FakeLoops()
        XP.logs.clear()

    def make(self, visible=1):
        w = Window(left=100, top=500, right=400, bottom=100, visible=visible, draw=lambda wid, r: None,
                   binding=imgui, contentType=XP.WindowContentTypePanelGraphics)
        self.fx.visible[w.windowID] = visible
        return w

    def test_close_box_calls_back_once(self):
        w, calls = self.make(), []
        w.setOnClose(calls.append)
        for _ in range(3):
            self.fx.tick()
        self.assertEqual(calls, [])                                   # visible: nothing to report
        self.fx.visible[w.windowID] = 0                               # what a close-box click does
        for _ in range(3):
            self.fx.tick()
        self.assertEqual(calls, [w])                                  # reported once, with the window
        w.delete()
        self.assertEqual(self.fx.loops, {})

    def test_plugin_hiding_is_not_a_close(self):
        w, calls = self.make(), []
        w.setOnClose(calls.append)
        w.setVisible(False)
        self.fx.tick()
        self.assertEqual(calls, [])
        self.assertFalse(w.isVisible())
        w.setVisible(True)
        self.fx.tick()
        self.fx.visible[w.windowID] = 0                               # now the user closes it
        self.fx.tick()
        self.assertEqual(calls, [w])
        w.delete()

    def test_created_hidden_is_not_a_close(self):
        w, calls = self.make(visible=0), []
        w.setOnClose(calls.append)
        self.fx.tick()
        self.assertEqual(calls, [])
        w.setVisible(True); self.fx.tick()
        self.fx.visible[w.windowID] = 0; self.fx.tick()
        self.assertEqual(calls, [w])
        w.delete()

    def test_reopened_window_reports_the_next_close(self):
        w, calls = self.make(), []
        w.setOnClose(calls.append)
        self.fx.visible[w.windowID] = 0; self.fx.tick()
        w.setVisible(True); self.fx.tick()
        self.fx.visible[w.windowID] = 0; self.fx.tick()
        self.assertEqual(len(calls), 2)
        w.delete()

    def test_callback_may_delete_the_window(self):
        w = self.make()
        w.setOnClose(lambda win: win.delete())
        lid = w._closeLoop
        self.fx.visible[w.windowID] = 0
        self.fx.tick()                                                # the fake asserts no destroy-from-inside
        self.assertIsNone(w.windowID)
        self.assertNotIn(lid, self.fx.scheduled())                    # it stopped itself
        other = self.make()
        other.setOnClose(lambda win: None)                            # next call from outside reaps it
        self.assertIn(lid, self.fx.destroyed)
        other.delete()
        self.assertEqual(self.fx.loops, {})

    def test_set_on_close_none_stops_watching(self):
        w, calls = self.make(), []
        w.setOnClose(calls.append)
        w.setOnClose(None)
        self.assertEqual(self.fx.loops, {})
        self.fx.visible[w.windowID] = 0; self.fx.tick()
        self.assertEqual(calls, [])
        w.delete()

    def test_callback_exception_is_logged_not_raised(self):
        w = self.make()

        def boom(win):
            raise RuntimeError("bad handler")
        w.setOnClose(boom)
        self.fx.visible[w.windowID] = 0
        self.fx.tick()
        self.assertTrue(any("onClose" in line for line in XP.logs), XP.logs[-2:])
        w.delete()


if __name__ == "__main__":
    unittest.main(verbosity=2)
