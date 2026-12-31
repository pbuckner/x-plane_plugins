"""Headless tests for xp_imgui host + adapters + panel-graphics renderers, for BOTH
imgui (pyimgui) and imgui-bundle's imgui, using a fake `xp`. Run: python3 test_adapters.py

No X-Plane, no OpenGL: only the panel-graphics path (xp.drawCalls) is exercised.
The OpenGL renderers (xprenderer*.py) need a live GL context and are NOT covered.
"""
import os
import sys
import types
import unittest
from unittest import mock

# X-Plane's folder: these tests run on the XPPython3, imgee and plugins installed there ($XPLANE overrides it).
XPLANE = os.path.expanduser(os.environ.get("XPLANE", "~/xp12"))
XPPY = os.path.join(XPLANE, "Resources", "plugins", "XPPython3")
_PLUGINS = os.path.join(XPLANE, "Resources", "plugins", "PythonPlugins")
sys.path += [_PLUGINS, os.path.join(_PLUGINS, "samples")]        # (plugins which a test imports)

# ---- fake xp -------------------------------------------------------------------


class FakeXP(types.ModuleType):
    UpFlag, DownFlag, ShiftFlag, OptionAltFlag, ControlFlag = 16, 8, 1, 2, 4
    MouseDown, MouseDrag, MouseUp = 1, 2, 3

    def __init__(self):
        super().__init__("XPPython3.xp")
        self._consts: dict[str, int] = {}
        self.logs: list[str] = []
        self.created = 0
        self.destroyed = 0
        self.draws: list[tuple] = []
        self.live: set[int] = set()

    def __getattr__(self, name):          # constants: stable distinct ints
        if name.startswith("__"):
            raise AttributeError(name)
        return self._consts.setdefault(name, 100 + len(self._consts))

    def log(self, s): self.logs.append(s)

    def createTexture(self, rgba, w, h):
        assert len(rgba) >= w * h * 4, "texture buffer too small"
        self.created += 1
        handle = self.created
        self.live.add(handle)
        return handle

    def destroyTexture(self, tex):
        assert tex in self.live, "destroying unknown/dead texture"
        self.live.discard(tex)
        self.destroyed += 1

    def drawCalls(self, vertices, indices, calls, indexSize=2):
        self.draws.append((len(vertices), len(indices), list(calls), indexSize))

    def transformPush(self): pass
    def transformPop(self): pass
    def transformTranslate(self, x, y): pass
    def transformScale(self, x, y): pass


XP = FakeXP()
pkg = types.ModuleType("XPPython3")
pkg.__path__ = [XPPY]
pkg.xp = XP
sys.modules["XPPython3"] = pkg
sys.modules["XPPython3.xp"] = XP
stub = types.ModuleType("XPPython3.xp_imgui")           # skip xp_imgui/__init__ (needs real xp)
stub.__path__ = [os.path.join(XPPY, "xp_imgui")]
sys.modules["XPPython3.xp_imgui"] = stub

import imgui as pyimgui_mod                                   # noqa: E402
from imgui_bundle import imgui as xp_mod               # noqa: E402  (XPPython3's ImGui (imgui-bundle's))
from XPPython3.xp_imgui.host import ImguiHost                 # noqa: E402


class TestHost(ImguiHost):
    def __init__(self, draw, binding):
        self._draw = draw
        super().__init__(draw=draw, contentType=XP.WindowContentTypePanelGraphics, binding=binding)

    def displaySize(self): return 300.0, 200.0
    def panelOrigin(self): return 0.0, 200.0
    def callUserDraw(self): self._draw()
    def hasInputFocus(self): return False
    def requestInputFocus(self, req): pass


BINDINGS = {"pyimgui": pyimgui_mod, "bundle": xp_mod}


class Base(unittest.TestCase):
    def setUp(self):
        XP.created = XP.destroyed = 0
        XP.draws.clear()
        XP.live.clear()
        XP.logs.clear()


class TestBothBindings(Base):
    def each(self):
        for name, mod in BINDINGS.items():
            with self.subTest(binding=name):
                XP.created = XP.destroyed = 0
                XP.draws.clear()
                XP.live.clear()
                yield name, mod

    def test_frame_draws_and_cleans_up(self):
        for name, mod in self.each():
            host = TestHost(lambda m=mod: m.text("hello"), name)
            self.assertEqual(host.bindingName, name)
            host.drawFrame()
            self.assertFalse(host.stop, XP.logs)
            self.assertTrue(XP.draws, "no xp.drawCalls issued")
            self.assertGreater(XP.draws[-1][0], 0)
            self.assertGreaterEqual(XP.created, 1, "font texture was not uploaded")
            host.deleteHost()
            self.assertEqual(XP.live, set(), "textures leaked after deleteHost")

    def test_click_between_draws_is_not_lost(self):
        """Press and release both arrive before the next draw (X-Plane can do this)."""
        for name, mod in self.each():
            clicks = []
            host = TestHost(lambda m=mod: clicks.append(1) if m.button("Press") else None, name)
            host.drawFrame()                      # layout
            host.setMouse(20, 20)
            host.drawFrame()                      # hover
            host.setMouse(20, 20, down=True)
            host.setMouseButton(False)            # release before any draw
            for _ in range(4):
                host.drawFrame()
            self.assertEqual(len(clicks), 1, f"{name}: expected exactly one click")
            self.assertFalse(host.stop, XP.logs)
            host.deleteHost()

    def test_wheel_and_keys_do_not_raise(self):
        for name, mod in self.each():
            host = TestHost(lambda m=mod: m.text("x"), name)
            host.drawFrame()
            host.addWheel(0, 1)
            host.addWheel(1, -1)
            host.drawFrame()
            self.assertFalse(host.stop, XP.logs)
            host.deleteHost()

    def test_two_hosts_two_bindings_coexist(self):
        a = TestHost(lambda: pyimgui_mod.text("a"), "pyimgui")
        b = TestHost(lambda: xp_mod.text("b"), "bundle")
        for _ in range(3):
            a.drawFrame()
            b.drawFrame()
        self.assertFalse(a.stop or b.stop, XP.logs)
        a.deleteHost()
        b.deleteHost()
        self.assertEqual(XP.live, set())

    def test_mouse_does_not_cross_contexts(self):
        a = TestHost(lambda: pyimgui_mod.text("a"), "pyimgui")
        b = TestHost(lambda: xp_mod.text("b"), "bundle")
        a.setMouse(5, 5, down=True)
        b.setMouse(7, 7)
        a.drawFrame()
        b.drawFrame()
        self.assertFalse(a.stop or b.stop, XP.logs)
        a.deleteHost()
        b.deleteHost()


class TestBundleAdapter(Base):
    def test_keymap_and_key_tracking(self):
        from XPPython3.xp_imgui._adapter_bundle import BundleAdapter
        ad = BundleAdapter()
        ctx = ad.create_context()
        ad.set_current_context(ctx)
        io = ad.get_io()
        ad.configure_io(io)
        self.assertEqual(ad._keymap[XP.VK_A & 0xff], xp_mod.Key.a)
        ad.handle_key(io, ord('a'), XP.DownFlag, XP.VK_A)
        self.assertIn(xp_mod.Key.a, ad._pressed)
        ad.handle_key(io, ord('a'), XP.UpFlag, XP.VK_A)
        self.assertNotIn(xp_mod.Key.a, ad._pressed)
        ad.handle_key(io, 0, XP.DownFlag, XP.VK_TAB)
        ad.release_all_keys(io)
        self.assertEqual(ad._pressed, set())
        ad.destroy_context(ctx)

    def test_configure_io_flags(self):
        from XPPython3.xp_imgui._adapter_bundle import BundleAdapter
        ad = BundleAdapter()
        ctx = ad.create_context()
        ad.set_current_context(ctx)
        io = ad.get_io()
        ad.configure_io(io)
        self.assertTrue(io.backend_flags & xp_mod.BackendFlags_.renderer_has_textures)
        self.assertFalse(io.config_nav_capture_keyboard)
        self.assertFalse(io.get_ini_filename())   # "" == disabled
        ad.destroy_context(ctx)


class TestBindingNames(Base):
    def test_names(self):
        """imgui-bundle's imgui is binding="bundle"; any other name is refused."""
        from XPPython3.xp_imgui._binding import resolve_binding, PYIMGUI, BUNDLE
        self.assertEqual(resolve_binding(None), PYIMGUI)
        self.assertEqual(resolve_binding(pyimgui_mod), PYIMGUI)
        self.assertEqual(resolve_binding(xp_mod), BUNDLE)
        self.assertEqual(resolve_binding("bundle"), BUNDLE)
        with self.assertRaisesRegex(ValueError, 'binding must be one of'):
            resolve_binding("xppython3")


class TestFontAtlasGrowth(Base):
    def test_bundle_new_glyphs_reupload_texture(self):
        """ImGui 1.92+ bakes glyphs on demand: drawing new characters must lead to a
        texture update, serviced without leaking handles."""
        text = ["abc"]
        host = TestHost(lambda: xp_mod.text(text[0]), "bundle")
        host.drawFrame()
        text[0] = "".join(chr(c) for c in range(0x391, 0x3c9))     # Greek: new glyphs
        for _ in range(4):
            host.drawFrame()
        self.assertFalse(host.stop, XP.logs)
        host.deleteHost()
        self.assertEqual(XP.live, set(), "texture handles leaked across atlas updates")
        self.assertEqual(XP.created, XP.destroyed)
        self.assertGreaterEqual(XP.created, 2, "new glyphs should have forced a texture re-upload")


class TestScrolling(Base):
    """Host.setScrolling(): the full-window ImGui window scrolls (default) or not, as FlyWithLua's
    float_wnd_set_scrolling; and wide content gets a horizontal scrollbar either way when allowed."""

    def frame_state(self, binding, allowed, content=(100, 600)):
        mod = BINDINGS[binding]
        seen = {}

        def draw():
            if binding == "bundle":
                mod.dummy(mod.ImVec2(*content))
                w = mod.internal.get_current_window()
                seen.update(scroll_y=w.scroll.y, max_y=w.scroll_max.y, max_x=w.scroll_max.x,
                            vbar=w.scrollbar_y, hbar=w.scrollbar_x, flags=int(w.flags))
            else:
                mod.dummy(*content)
                seen.update(scroll_y=mod.get_scroll_y(), max_y=mod.get_scroll_max_y(), max_x=mod.get_scroll_max_x())
        host = TestHost(draw, binding)
        host.setScrolling(allowed)
        self.assertEqual(host.getScrolling(), allowed)
        for _ in range(3):
            host.setMouse(50, 50); host.drawFrame()
        host.addWheel(0, -3)                                       # wheel down over the window
        for _ in range(3):
            host.setMouse(50, 50); host.drawFrame()
        self.assertFalse(host.stop, XP.logs[-1:])
        host.deleteHost()
        return seen

    def test_default_scrolls_with_the_wheel(self):
        for binding in BINDINGS:
            with self.subTest(binding=binding):
                st = self.frame_state(binding, True)
                self.assertGreater(st["max_y"], 0)
                self.assertGreater(st["scroll_y"], 0, "the wheel scrolled the page")

    def test_disabled_has_no_scrollbar_and_ignores_the_wheel(self):
        for binding in BINDINGS:
            with self.subTest(binding=binding):
                st = self.frame_state(binding, False)
                self.assertEqual(st["scroll_y"], 0, "the wheel must not scroll the page")
                if binding == "bundle":
                    self.assertFalse(st["vbar"])
                    F = xp_mod.WindowFlags_
                    self.assertTrue(st["flags"] & F.no_scrollbar and st["flags"] & F.no_scroll_with_mouse)

    def test_wide_content_gets_a_horizontal_scrollbar(self):
        st = self.frame_state("bundle", True, content=(900, 50))
        self.assertGreater(st["max_x"], 0)
        self.assertTrue(st["hbar"])
        st = self.frame_state("bundle", False, content=(900, 50))
        self.assertFalse(st["hbar"])                               # scrolling off: no scrollbars at all


class TestPyimguiInput(Base):
    """pyimgui windows: Return (not only the keypad's Enter) ends a text field, and the clipboard is the system's."""

    def test_return_and_enter(self):
        mod = BINDINGS["pyimgui"]
        for name in ("VK_RETURN", "VK_ENTER"):
            with self.subTest(key=name):
                seen = {"n": 0, "entered": 0, "text": ""}

                def draw():
                    seen["n"] += 1
                    if seen["n"] == 1:
                        mod.set_keyboard_focus_here()
                    entered, seen["text"] = mod.input_text("##t", seen["text"], 64,
                                                           mod.INPUT_TEXT_ENTER_RETURNS_TRUE)
                    seen["entered"] += entered
                host = TestHost(draw, "pyimgui")
                for _ in range(3):
                    host.drawFrame()
                host.handleKey(ord("x"), XP.DownFlag, 88, 0)
                host.drawFrame()
                self.assertEqual((seen["text"], seen["entered"]), ("x", 0))
                host.handleKey(13, XP.DownFlag, getattr(XP, name), 0)
                host.drawFrame()
                host.handleKey(13, XP.UpFlag, getattr(XP, name), 0)
                host.drawFrame()
                self.assertFalse(host.stop, XP.logs[-1:])
                self.assertEqual((seen["text"], seen["entered"]), ("x", 1))
                host.deleteHost()

    @unittest.skipIf(sys.platform == "win32", "ImGui's own clipboard")
    def test_clipboard(self):
        from XPPython3.utils import paste
        clip = ["from outside"]
        with mock.patch.object(paste, "getClipboard", lambda: clip), \
                mock.patch.object(paste, "putClipboard", lambda text: clip.__setitem__(0, text)):
            seen = []
            mod = BINDINGS["pyimgui"]

            def draw():
                seen.append(mod.get_clipboard_text())
                mod.set_clipboard_text("from ImGui")
            host = TestHost(draw, "pyimgui")
            host.drawFrame()
            self.assertFalse(host.stop, XP.logs[-1:])
            host.deleteHost()
        self.assertEqual((seen, clip), (["from outside"], ["from ImGui"]))


class TestBackgroundAlpha(Base):
    """Host.setBackgroundAlpha(): the full-window ImGui window's background, before draw() is called."""

    def background(self, binding, alpha):
        """(alpha of the first vertex, vertices) of a frame: the background is drawn first, if at all."""
        mod = BINDINGS[binding]
        seen = {}

        def draw():
            dl = mod.get_window_draw_list()
            if binding == "bundle":
                seen["n"] = dl.vtx_buffer.size()
                seen["a"] = (dl.vtx_buffer[0].col >> 24) if seen["n"] else None
            else:
                seen["n"] = seen["a"] = None               # (pyimgui does not expose it)
        host = TestHost(draw, binding)
        host.setBackgroundAlpha(alpha)
        self.assertEqual(host.getBackgroundAlpha(), alpha)
        for _ in range(2):
            host.drawFrame()
        self.assertFalse(host.stop, XP.logs[-1:])
        host.deleteHost()
        return seen

    def test_alpha(self):
        default = self.background("bundle", None)
        self.assertEqual(self.background("bundle", 1.0)["a"], 255)
        self.assertEqual(self.background("bundle", 0.5)["a"], 128)
        self.assertLess(self.background("bundle", 0.0)["n"], default["n"], "no background at all")

    def test_pyimgui_accepts_it(self):
        if "pyimgui" in BINDINGS:
            for alpha in (None, 0.0, 0.5):
                self.background("pyimgui", alpha)

    def test_bad_values(self):
        host = TestHost(lambda: None, "bundle")
        for bad in (-0.1, 1.5, float("nan")):
            with self.assertRaises(ValueError):
                host.setBackgroundAlpha(bad)
        self.assertIsNone(host.getBackgroundAlpha())
        host.deleteHost()


if __name__ == "__main__":
    unittest.main(verbosity=2)
