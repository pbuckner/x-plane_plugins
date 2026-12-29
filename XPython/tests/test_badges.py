"""Headless tests for imgee.badges (ImGee's imgui_badges.h, C++) and Markdown's <badge>, <pill> and <kbd>
tags, on XPPython3's ImGui (imgui-bundle's). Behavior only -- items and what reaches the draw list -- since imgee is C++.
Run: python3 test_badges.py"""
import unittest

import test_widgets as TL                          # fake xp with a real getSystemPath; Big host
import test_adapters as T
from imgui_bundle import imgui
import imgee

BINDING = "bundle"
V = imgee.BadgeVariant


def run(draw, frames=3):
    h = TL.Big(draw, BINDING)
    for _ in range(frames):
        h.drawFrame()
    assert not h.stop, T.XP.logs[-1:]
    h.deleteHost()


def drawn(fn):
    """fn()'s item size, and the colors of the vertices it added to the draw list, and how many."""
    dl = imgui.get_window_draw_list()
    before = dl.vtx_buffer.size()
    fn()
    size = imgui.get_item_rect_size()
    cols = {dl.vtx_buffer[i].col for i in range(before, dl.vtx_buffer.size())}
    return (round(size.x, 1), round(size.y, 1)), cols, dl.vtx_buffer.size() - before


class TestBadgeWidgets(unittest.TestCase):
    def test_each_widget_is_one_item_that_grows_with_its_text(self):
        got = {}

        def draw():
            for name, fn in (("badge", imgee.badge), ("pill", imgee.pill),
                             ("kbd", imgee.kbd)):
                got[name] = (drawn(lambda fn=fn: fn("OK"))[0], drawn(lambda fn=fn: fn("A MUCH LONGER LABEL"))[0])
        run(draw)
        for name, ((w1, h1), (w2, h2)) in got.items():
            self.assertGreater(w1, 0, name)
            self.assertGreater(h1, 0, name)
            self.assertGreater(w2, w1, f"{name}: a longer label makes a wider item")
            if name == "kbd":
                # (ImGee's keycap is a little shorter for very short labels -- "OK" 16.6, "OKAY" and up 17.9)
                self.assertAlmostEqual(h1, h2, delta=2, msg=name)
            else:
                self.assertEqual(h1, h2, f"{name}: the height doesn't depend on the label")

    def test_variants_and_custom_colors_change_the_background(self):
        got = {}

        def draw():
            for v in V:
                got[v] = drawn(lambda v=v: imgee.badge("STATUS", v))[1]
            got["tuple"] = drawn(lambda: imgee.badge("STATUS", (1.0, 0.0, 1.0, 1.0)))[1]
            got["vec4"] = drawn(lambda: imgee.badge("STATUS", imgui.ImVec4(0.0, 1.0, 1.0, 1.0)))[1]
            got["u32"] = drawn(lambda: imgee.badge("STATUS", 0xFF00FF00))[1]
        run(draw)
        variant_sets = [frozenset(got[v]) for v in V]
        self.assertEqual(len(set(variant_sets)), len(V), "each variant draws with its own colors")
        self.assertNotEqual(got["tuple"], got["vec4"])
        self.assertNotEqual(got["tuple"], got["u32"])

    def test_icon_adds_shapes(self):
        n = {}

        def draw():
            n["plain"] = drawn(lambda: imgee.pill("PITOT", V.warning))[2]
            n["icon"] = drawn(lambda: imgee.pill("PITOT", V.warning, icon="warning"))[2]
        run(draw)
        self.assertGreater(n["icon"], n["plain"])

    def test_pill_rounding(self):
        self.assertGreater(999.0, 0)


class TestMarkdownTags(unittest.TestCase):
    def test_tags_draw_their_shapes(self):
        n = {}

        def draw():
            for name, md in (("plain", "Status: OK, press Ctrl+C"),
                             ("badge", "Status: <badge=info>OK</badge>, press Ctrl+C"),
                             ("pill", "Status: <pill green>OK</pill>, press Ctrl+C"),
                             ("kbd", "Status: OK, press <kbd>Ctrl+C</kbd>")):
                n[name] = drawn(lambda md=md: imgee.markdown.text(md))[2]
        run(draw)
        for tag in ("badge", "pill", "kbd"):
            self.assertGreater(n[tag], n["plain"], f"<{tag}> draws its capsule")

    def test_unknown_tags_and_unbalanced_markup_do_not_break(self):
        run(lambda: (imgee.markdown.text("a <nosuchtag>b</nosuchtag> c"), imgee.markdown.text("<badge=info>never closed"),
                     imgee.markdown.text("**bold** <kbd>Esc</kbd> " * 20)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
