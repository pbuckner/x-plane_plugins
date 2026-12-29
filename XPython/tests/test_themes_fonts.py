"""Headless tests for imgee.themes (ImGee's imgui_styles.h, C++), the fonts in imgee.FONT_DIR,
and imgee.typography's font roles, on XPPython3's ImGui (imgui-bundle's). Run: python3 test_themes_fonts.py"""
import os
import unittest

import test_widgets as TL                          # fake xp with a real getSystemPath; Big host
import test_adapters as T
import imgee
from imgui_bundle import imgui
import imgee
from imgee import themes

BINDING = "bundle"
FONTS_DIR = imgee.FONT_DIR

C = imgui.Col_


def col(c):
    v = imgui.get_style().color_(c)
    return tuple(round(x, 3) for x in (v.x, v.y, v.z, v.w))


class Ctx(unittest.TestCase):
    def setUp(self):
        self.ctx = imgui.create_context()
        imgui.set_current_context(self.ctx)

    def tearDown(self):
        imgui.destroy_context(self.ctx)


class TestThemes(Ctx):
    def test_values_are_imgees(self):
        # spot checks against ImGee's themes/imgui_styles.h
        imgee.style_colors_charcoal()
        self.assertEqual(col(C.window_bg), (0.16, 0.17, 0.20, 0.96))
        self.assertEqual(col(C.text), (0.96, 0.96, 0.96, 1.0))
        self.assertEqual(col(C.table_row_bg_alt), (1.0, 1.0, 1.0, 0.035))
        self.assertEqual(col(C.tab_selected), (0.30, 0.33, 0.39, 1.0))    # the IMGUI_VERSION >= 19090 branch
        imgee.style_colors_rusty()
        self.assertNotEqual(col(C.window_bg), (0.16, 0.17, 0.20, 0.96))

    def test_result_does_not_depend_on_the_previous_theme(self):
        imgui.style_colors_light()
        imgee.style_colors_charcoal()
        after_light = [col(c) for c in range(int(C.count))]
        imgui.style_colors_classic()
        imgee.style_colors_charcoal()
        self.assertEqual([col(c) for c in range(int(C.count))], after_light)

    def test_default_theme_is_charcoal_and_pulldown_order(self):
        imgee.apply_default_theme()
        charcoal = col(C.window_bg)
        for i, name in enumerate(themes.THEME_NAMES):
            themes.apply_theme(i)
        themes.apply_theme(0)
        self.assertEqual(col(C.window_bg), charcoal)
        self.assertEqual(len(themes.THEME_NAMES), len(themes.THEME_TIPS))
        themes.apply_theme(2)
        dark = col(C.window_bg)
        imgui.style_colors_dark()
        self.assertEqual(col(C.window_bg), dark)


class TestFonts(unittest.TestCase):
    NAMES = ("Roboto-Light.ttf", "Roboto-Regular.ttf", "Roboto-Medium.ttf", "Roboto-Bold.ttf",
             "Roboto-Italic.ttf", "Roboto-BoldItalic.ttf", "RobotoMono-Regular.ttf")

    def test_bundled_fonts_and_licenses_exist(self):
        for name in self.NAMES:
            p = os.path.join(FONTS_DIR, name)
            self.assertTrue(os.path.getsize(p) > 50_000, p)
        for lic in ("LICENSE-OFL-1.1.txt", "LICENSE-Apache-2.0.txt", "README.txt"):
            self.assertTrue(os.path.exists(os.path.join(FONTS_DIR, lic)), lic)

    def test_font_roles_in_a_window(self):
        """The bundled fonts, loaded into a window's atlas as typography roles: title / mono text use them."""
        seen = {}

        def draw():
            if not seen:
                atlas, R = imgui.get_io().fonts, imgee.ImFontRole
                for role, name in ((R.title, "Roboto-Medium.ttf"), (R.monospace, "RobotoMono-Regular.ttf")):
                    imgee.set_font_role(role, atlas.add_font_from_file_ttf(os.path.join(FONTS_DIR, name), 18))
                seen["loaded"] = True
            imgee.push_font_role(imgee.ImFontRole.monospace)
            seen["mono_font"] = imgui.get_font()
            imgee.pop_font_role()
            seen["body_font"] = imgui.get_font()
            imgee.title_text("Title")
            imgee.mono_text("mono")
        h = TL.Big(draw, BINDING)
        for _ in range(3):
            h.drawFrame()
        self.assertFalse(h.stop, T.XP.logs[-1:])
        self.assertIsNot(seen["mono_font"], seen["body_font"], "the monospace role pushes its own font")
        h.deleteHost()


    def test_default_markdown_roles(self):
        """Every window starts with Markdown's bold / italic / bold-italic / code roles (xp_imgui's default), each
        its own font in that window's atlas; a second window gets its own."""
        R, seen = imgee.ImFontRole, []

        def draw():
            seen.append({r: imgee.get_font(r) for r in (R.bold, R.italic, R.bold_italic, R.monospace)}
                        | {"body": imgui.get_font()})
        hosts = [TL.Big(draw, BINDING), TL.Big(draw, BINDING)]
        for h in hosts:
            h.drawFrame()
            self.assertFalse(h.stop, T.XP.logs[-1:])
        for got in seen:
            fonts = [got[r] for r in (R.bold, R.italic, R.bold_italic, R.monospace)]
            self.assertTrue(all(f is not None for f in fonts), got)
            self.assertEqual(len({id(f) for f in fonts + [got["body"]]}), 5, "five different fonts")
        self.assertIsNot(seen[0][R.bold], seen[1][R.bold], "each window: its own atlas's fonts")
        for h in hosts:
            h.deleteHost()


class TestSharedTheme(unittest.TestCase):
    """themes.SharedTheme: one theme for a plugin's windows, not for every plugin."""

    def bg(self, h):
        imgui.set_current_context(h.imgui_context)
        c = imgui.get_style().color_(C.window_bg)
        return (round(c.x, 2), round(c.y, 2), round(c.z, 2))

    def host(self, theme):
        h = TL.Big(lambda: None, BINDING)
        h.setTheme(theme)
        h.drawFrame()
        return h

    def test_windows_of_one_plugin_follow_and_others_do_not(self):
        plugin_a, plugin_b = themes.SharedTheme(), themes.SharedTheme()
        a1, a2, b1 = self.host(plugin_a), self.host(plugin_a), self.host(plugin_b)
        self.assertEqual(self.bg(a1), self.bg(b1))                  # both start on Charcoal
        plugin_a.set(1)                                              # Rusty, from one window of plugin A
        for h in (a1, a2, b1):
            h.drawFrame()
        self.assertEqual(self.bg(a1), self.bg(a2))
        self.assertNotEqual(self.bg(a1), self.bg(b1))               # plugin B is untouched
        for h in (a1, a2, b1):
            h.deleteHost()
        self.assertEqual(plugin_a._applied, {})                      # forgotten with the windows
        self.assertEqual(plugin_b._applied, {})

    def test_applies_once_per_change(self):
        calls = []
        theme = themes.SharedTheme(lambda: calls.append(1))
        h = self.host(theme)
        for _ in range(4):
            h.drawFrame()
        self.assertEqual(len(calls), 1)
        theme.set(2)
        theme.set(2)                                                 # same value: no new generation
        h.drawFrame(); h.drawFrame()
        dark = self.bg(h)
        ctx = imgui.create_context(); imgui.set_current_context(ctx)
        imgui.style_colors_dark()
        c = imgui.get_style().color_(C.window_bg)
        self.assertEqual(dark, (round(c.x, 2), round(c.y, 2), round(c.z, 2)))    # ImGui Dark
        imgui.destroy_context(ctx)
        self.assertEqual(theme.index, 2)
        h.setTheme(None)                                             # stop following: colors stay
        theme.set(4)
        h.drawFrame()
        self.assertEqual(self.bg(h), dark)
        h.deleteHost()


if __name__ == "__main__":
    unittest.main(verbosity=2)
