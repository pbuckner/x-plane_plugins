"""Headless tests for imgee.icons (ImGee's imgui_icons.h, C++) and Markdown's <icon NAME /> tag, on
XPPython3's ImGui (imgui-bundle's). Behavior only -- what reaches the draw list -- since imgee is C++.
Run: python3 test_icons.py"""
import struct
import unittest
import zlib

import test_widgets as TL                          # fake xp with a real getSystemPath; Big host
import test_adapters as T
from imgui_bundle import imgui
import imgee

BINDING = "bundle"
ICONS = ("undo", "redo", "check", "cross", "gear", "warning", "plane", "circle", "search", "caret-up",
         "arrow-up", "arrow-down", "arrow-left", "arrow-right")          # (arrows: ImGee v1.5.5)


def run(draw, frames=3):
    h = TL.Big(draw, BINDING)
    for _ in range(frames):
        h.drawFrame()
    assert not h.stop, T.XP.logs[-1:]
    return h


def vertices_of(fn):
    """How many vertices fn() adds to the current window's draw list."""
    dl = imgui.get_window_draw_list()
    before = dl.vtx_buffer.size()
    fn()
    return dl.vtx_buffer.size() - before


def png(width, height):
    """A red PNG."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = (b"\0" + b"\xff\0\0" * width) * height
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class TestNames(unittest.TestCase):
    def test_spellings_are_the_same_icon(self):
        # normalize_icon_name is not bound (internal): every spelling must still be recognised like its icon.
        for raw, want in (("undo", "undo"), ("ICON_FA_UNDO", "undo"), (":undo:", "undo"), ("fa-undo", "undo"),
                          ("reset", "undo"), ("refresh", "undo"), ("↺", "undo"), ("[↺]", "undo"),
                          ("restore", "redo"), ("caret_up", "caret-up"), ("▲", "caret-up"), ("^", "caret-up"),
                          ("ok", "check"), ("✓", "check"), ("times", "cross"), ("cog", "gear"),
                          ("exclamation-triangle", "warning"), ("airplane", "plane"), ("dot", "circle"),
                          ("ICON_SEARCH", "search"), ("up-arrow", "arrow-up"), ("↓", "arrow-down"),
                          ("left-arrow", "arrow-left"), ("→", "arrow-right"), ("", "")):
            if raw:
                self.assertEqual(imgee.is_vector_icon(raw), imgee.is_vector_icon(want), raw)
        self.assertTrue(imgee.is_vector_icon("Settings"))
        self.assertFalse(imgee.is_vector_icon("folder"))           # named in ImGee's aliases, but not drawn


class TestDrawing(unittest.TestCase):
    def test_icons_draw_and_unknown_does_not(self):
        got = {}

        def draw():
            dl = imgui.get_window_draw_list()
            for n in ICONS:
                drawn = []
                got[n] = (vertices_of(lambda n=n: drawn.append(
                    imgee.draw_vector_icon(dl, imgui.ImVec2(10, 10), 20, 0xFFFFFFFF, n))) > 0, drawn[0])
            got["?"] = imgee.draw_vector_icon(dl, imgui.ImVec2(10, 10), 20, 0xFFFFFFFF, "no-such-icon")
        run(draw).deleteHost()
        for n in ICONS:
            self.assertEqual(got[n], (True, True), n)
        self.assertFalse(got["?"])

    def test_widgets(self):
        seen = {}

        def draw():
            imgee.icon("undo")
            seen["ib"] = imgee.icon_button("##x", "gear", tooltip="tip")
            seen["bi"] = imgee.icon_button("Settings##s", "gear", icon_on_right=True)
            seen["rb"] = imgee.reset_button("r", True)
        run(draw).deleteHost()
        self.assertEqual(seen, {"ib": False, "bi": False, "rb": False})

    def test_icon_button_reports_a_click(self):
        st = {"clicks": 0}

        def draw():
            imgui.set_cursor_pos(imgui.ImVec2(10, 10))
            if imgee.icon_button("##g", "gear", imgui.ImVec2(30, 30)):
                st["clicks"] += 1
        h = run(draw)
        for _ in range(2):
            h.setMouse(25, 25); h.drawFrame()
        TL.click(h, 25, 25)
        self.assertEqual(st["clicks"], 1)
        h.deleteHost()


class TestIconTag(unittest.TestCase):
    def test_icon_tag_draws_the_icon(self):
        n = {}

        def draw():
            n["plain"] = vertices_of(lambda: imgee.markdown.text("Click () and done"))
            n["icon"] = vertices_of(lambda: imgee.markdown.text("Click (<icon undo />) and done"))
        run(draw).deleteHost()
        self.assertGreater(n["icon"], n["plain"], "the <icon> tag adds the icon's shapes")

    def test_memory_images(self):
        ok, w, h = imgee.register_memory_image("beacon", png(32, 32))
        try:
            self.assertTrue(ok)
            self.assertGreater(w * h, 0)
            self.assertTrue(imgee.has_memory_image("beacon"))
            run(lambda: imgee.markdown.text("x <icon beacon /> y")).deleteHost()      # renders (with the image)
        finally:
            imgee.unregister_memory_image("beacon")
        self.assertFalse(imgee.has_memory_image("beacon"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
