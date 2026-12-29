"""Headless tests for imgee.tooltip (ImGee's TimedTooltip, C++) on XPPython3's ImGui (imgui-bundle's): the hover delay,
the display time, the proxy and stationary forms, configs. Behavior only, since imgee is C++.
Run: python3 test_tooltip.py"""
import copy
import unittest

import test_widgets as TL                          # fake xp with a real getSystemPath; Big host
import test_adapters as T
from imgui_bundle import imgui
import imgee

BINDING = "bundle"
BTN = (20, 20, 120, 30)                            # x, y, w, h
INSIDE, OUTSIDE = (60, 35), (500, 500)


def fast(**over):
    """A config with short timings, so the tests run in few frames."""
    cfg = imgee.timed_tooltip.get_current_tooltip_config()
    cfg.hover_delay_cycles = 5
    cfg.max_display_cycles = 40
    cfg.grace_period_cycles = 2
    for k, v in over.items():
        setattr(cfg, k, v)
    return cfg


class Rig:
    """A host with a button and a tooltip attached to it; shown[] records the tooltip call's result per frame."""
    def __init__(self, tip):
        self.shown = []

        def draw():
            imgui.set_cursor_pos(imgui.ImVec2(BTN[0], BTN[1]))
            imgui.button("Button", imgui.ImVec2(BTN[2], BTN[3]))
            self.shown.append(bool(tip()))
        self.h = TL.Big(draw, BINDING)

    def frames(self, n, mouse=INSIDE):
        for _ in range(n):
            self.h.setMouse(*mouse)
            self.h.drawFrame()
            assert not self.h.stop, T.XP.logs[-1:]
        return self.shown[-n:]

    def close(self):
        self.h.deleteHost()


class TestTimings(unittest.TestCase):
    def test_appears_only_after_the_hover_delay(self):
        cfg = fast()
        r = Rig(lambda: imgee.timed_tooltip.text("Hello tooltip", config=cfg))
        r.frames(3, OUTSIDE)
        early = r.frames(3)                                  # just hovered: still within the delay
        later = r.frames(10)
        self.assertNotIn(True, early)
        self.assertIn(True, later)
        r.close()

    def test_never_appears_without_hovering(self):
        cfg = fast()
        r = Rig(lambda: imgee.timed_tooltip.text("Hello tooltip", config=cfg))
        self.assertNotIn(True, r.frames(40, OUTSIDE))
        r.close()

    def test_hides_after_its_display_time_and_comes_back_on_a_new_hover(self):
        cfg = fast(enable_wiggle_latch=False)
        r = Rig(lambda: imgee.timed_tooltip.text("Hello tooltip", config=cfg))
        r.frames(2, OUTSIDE)
        hovered = r.frames(400)                              # the mouse stays on the button
        self.assertIn(True, hovered)
        self.assertFalse(hovered[-1], "auto-hidden after its display time, though still hovered")
        r.frames(10, OUTSIDE)                                # leave ...
        self.assertIn(True, r.frames(15), "... and a new hover shows it again")
        r.close()

    def test_markdown_and_unwrapped_forms(self):
        cfg = fast()
        for tip in (lambda: imgee.timed_tooltip.text_md("**Arms LNAV** -- needs <kbd>GPS</kbd>", config=cfg),
                    lambda: imgee.timed_tooltip.text("100% literal <not markup>", wrap=False, config=cfg)):
            r = Rig(tip)
            r.frames(2, OUTSIDE)
            self.assertIn(True, r.frames(12))
            r.close()

    def test_wrap_false_does_not_wrap(self):
        """wrap=False on text and text_md, with and without toggle_on_click: one line, as wide as the window allows;
        wrapped, about default_wrap_width (360). The config passed is not changed."""
        tt = imgee.timed_tooltip
        long_line = "word " * 120
        for f, toggle in ((tt.text, False), (tt.text_md, False), (tt.text, True), (tt.text_md, True)):
            widths = []
            for wrap in (True, False):
                cfg = fast()
                r = Rig(lambda: f(long_line, wrap=wrap, toggle_on_click=toggle, config=cfg))
                r.frames(2, OUTSIDE)
                self.assertIn(True, r.frames(14))
                imgui.set_current_context(r.h.imgui_context)
                widths.append(max(w.size.x for w in imgui.get_current_context().windows
                                  if w.was_active and w.name.startswith("##TT_")))
                self.assertEqual(cfg.default_wrap_width, fast().default_wrap_width)
                r.close()
            wrapped, unwrapped = widths
            self.assertLess(wrapped, 400, f.__name__)
            self.assertGreater(unwrapped, 2 * wrapped, f.__name__)

    def test_toggle_on_click_none_follows_the_item_false_overrides_it(self):
        """imgee.button marks itself click-toggled: toggle_on_click=None (the default) follows it -- a click shows the
        tooltip at once; False overrides it -- no tooltip before the hover delay."""
        tt = imgee.timed_tooltip
        for f in (tt.text, tt.text_md):
            for toggle, expect in ((None, True), (False, False)):
                cfg = fast(hover_delay_cycles=60)
                shown = []

                def draw():
                    imgui.set_cursor_pos(imgui.ImVec2(BTN[0], BTN[1]))
                    imgee.button("Button", (BTN[2], BTN[3]))
                    shown.append(bool(f("tip", toggle_on_click=toggle, config=cfg)))
                h = TL.Big(draw, BINDING)
                for mouse, down, n in ((OUTSIDE, None, 2), (INSIDE, None, 1), (INSIDE, True, 1), (INSIDE, False, 4)):
                    for _ in range(n):
                        if down is False:
                            h.setMouseButton(False)
                        else:
                            h.setMouse(*mouse, down=down)
                        h.drawFrame()
                        self.assertFalse(h.stop, T.XP.logs[-1:])
                self.assertEqual(shown[-1], expect, f"{f.__name__}, toggle_on_click={toggle}")
                h.deleteHost()

    def test_toggle_on_click_shows_at_once_and_hides_on_the_next_click(self):
        """toggle_on_click=True (ImGee's TextLink): a click shows the tooltip without the hover delay; the next click
        hides it. Without it, a click shows nothing before the delay."""
        tt = imgee.timed_tooltip
        for f in (tt.text, tt.text_md):
            for toggle in (True, False):
                cfg = fast(hover_delay_cycles=60)                # far longer than the frames below
                r = Rig(lambda: f("tip", toggle_on_click=toggle, config=cfg))
                r.frames(2, OUTSIDE)
                r.frames(1)
                r.h.setMouse(*INSIDE, down=True)
                r.frames(1)
                r.h.setMouseButton(False)
                shown = r.frames(4)
                if toggle:
                    self.assertTrue(shown[-1], f"{f.__name__}: shown at once by the click")
                    r.h.setMouse(*INSIDE, down=True)
                    r.frames(1)
                    r.h.setMouseButton(False)
                    self.assertFalse(r.frames(4)[-1], f"{f.__name__}: hidden by the next click")
                else:
                    self.assertNotIn(True, shown, f"{f.__name__}: no tooltip before the hover delay")
                r.close()


class TestForms(unittest.TestCase):
    def test_proxy_follows_the_flag_not_the_last_item(self):
        cfg = fast()
        flag = {"hovered": False}
        r = Rig(lambda: imgee.timed_tooltip.text_proxy("##proxy", flag["hovered"], "proxy tip", config=cfg))
        self.assertNotIn(True, r.frames(12), "not hovered: no tooltip, though the mouse is on the button")
        flag["hovered"] = True
        self.assertIn(True, r.frames(12, OUTSIDE), "hovered (by the flag): the tooltip, wherever the mouse is")
        r.close()

    def test_proxy_click_hides_and_toggle_shows_at_once(self):
        """text_proxy and text_md_proxy alike: nothing comes from the previous item, so toggle_on_click=True shows the
        tooltip at once only on a click passed as is_clicked, without the hover delay."""
        tt = imgee.timed_tooltip

        def click(r):
            r.h.setMouse(*INSIDE, down=True)
            r.frames(1)
            r.h.setMouseButton(False)
            return r.frames(4)
        for f in (tt.text_proxy, tt.text_md_proxy):
            cfg = fast()
            r = Rig(lambda: f("##proxy", imgui.is_item_hovered(), "proxy tip", config=cfg))
            r.frames(2, OUTSIDE)
            self.assertTrue(r.frames(12)[-1], f"{f.__name__}: shown after the hover delay")
            # (a press on a widget hides it anyway: ImGee closes a shown tooltip when another id becomes active)
            self.assertFalse(click(r)[-1], f"{f.__name__}: pressing the widget hides it, is_clicked or not")
            r.close()
            r = Rig(lambda: f("##proxy", imgui.is_item_hovered(), "proxy tip", is_clicked=imgui.is_item_clicked(),
                              config=cfg))
            r.frames(2, OUTSIDE)
            self.assertTrue(r.frames(12)[-1], f"{f.__name__}: shown after the hover delay")
            self.assertFalse(click(r)[-1], f"{f.__name__}: is_clicked=True hides it")
            r.close()
            cfg = fast(hover_delay_cycles=60)
            r = Rig(lambda: f("##proxy", imgui.is_item_hovered(), "proxy tip", toggle_on_click=True,
                              is_clicked=imgui.is_item_clicked(), config=cfg))
            r.frames(2, OUTSIDE)
            r.frames(1)
            self.assertTrue(click(r)[-1], f"{f.__name__}: toggle_on_click shows it at once")
            r.close()

    def test_stationary_tooltip_runs_its_body_while_shown(self):
        cfg = fast()
        body = []

        def tip():
            if imgui.is_item_hovered() and imgee.timed_tooltip.begin_stationary_tooltip("##stat", config=cfg):
                body.append(1)
                imgui.text("stationary")
                imgee.timed_tooltip.end_stationary_tooltip("##stat")
                return True
            return False
        r = Rig(tip)
        r.frames(2, OUTSIDE)
        self.assertIn(True, r.frames(15))
        self.assertTrue(body)
        r.close()

    def test_stationary_click_and_context_managers(self):
        """begin_stationary_tooltip and the stationary_tooltip context managers, on a real click: is_clicked=None
        follows the item (the proxy is given imgui.is_item_clicked()), so a click hides a shown tooltip; toggle_on_click=True shows it at once, without the
        hover delay. The context manager runs the body while shown and makes the end call."""
        tt = imgee.timed_tooltip

        def click(r):
            r.h.setMouse(*INSIDE, down=True)
            r.frames(1)
            r.h.setMouseButton(False)
            return r.frames(4)

        def begin_form(**kw):
            def tip():
                if tt.begin_stationary_tooltip("##stc", **kw):
                    imgui.text("stationary")
                    tt.end_stationary_tooltip("##stc")
                    return True
                return False
            return tip

        def cm_form(proxy, **kw):
            def tip():
                cm = tt.stationary_tooltip_proxy("##stcm", imgui.is_item_hovered(), is_clicked=imgui.is_item_clicked(),
                                                 **kw) if proxy \
                    else tt.stationary_tooltip("##stcm", **kw)
                with cm as shown:
                    if shown:
                        imgui.text("stationary")
                return shown
            return tip

        for name, make in (("begin_stationary_tooltip", begin_form),
                           ("stationary_tooltip", lambda **kw: cm_form(False, **kw)),
                           ("stationary_tooltip_proxy", lambda **kw: cm_form(True, **kw))):
            r = Rig(make(config=fast()))
            r.frames(2, OUTSIDE)
            self.assertTrue(r.frames(12)[-1], f"{name}: shown after the hover delay")
            self.assertFalse(click(r)[-1], f"{name}: a click on the item hides it")
            r.close()
            r = Rig(make(toggle_on_click=True, config=fast(hover_delay_cycles=60)))
            r.frames(2, OUTSIDE)
            r.frames(1)
            self.assertTrue(click(r)[-1], f"{name}: toggle_on_click shows it at once")
            self.assertFalse(click(r)[-1], f"{name}: the next click hides it")
            r.close()

    def test_clear_active_tooltip_hides_it(self):
        cfg = fast()
        r = Rig(lambda: imgee.timed_tooltip.text("Hello tooltip", config=cfg))
        r.frames(2, OUTSIDE)
        self.assertTrue(r.frames(12)[-1])
        imgui.set_current_context(r.h.imgui_context)
        imgee.timed_tooltip.clear_active_tooltip()
        self.assertFalse(r.frames(1)[-1], "hidden at once")
        r.close()


class TestConfig(unittest.TestCase):
    def test_copies_are_independent(self):
        a = imgee.timed_tooltip.get_current_tooltip_config()
        b = copy.copy(a)
        b.max_display_cycles = a.max_display_cycles * 2
        self.assertNotEqual(a.max_display_cycles, b.max_display_cycles)

    def test_default_config_applies_and_resets(self):
        try:
            imgee.timed_tooltip.set_default_tooltip_config(fast(hover_delay_cycles=3))
            r = Rig(lambda: imgee.timed_tooltip.text("default config"))   # no config: the default one
            r.frames(2, OUTSIDE)
            self.assertIn(True, r.frames(8), "the default's short delay applies")
            r.close()
        finally:
            imgee.timed_tooltip.set_default_tooltip_config(None)
        self.assertIsNone(imgee.timed_tooltip.get_default_tooltip_config())


if __name__ == "__main__":
    unittest.main(verbosity=2)
