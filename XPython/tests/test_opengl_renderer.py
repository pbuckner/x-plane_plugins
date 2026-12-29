"""The OpenGL renderers (xprenderer.py, xprenderer_bundle.py) must bind textures through XPLM.

Regression: they called glBindTexture directly. That binds to whichever texture unit X-Plane left
active, so every glyph sampled the wrong texture and drew as a solid white square. XPLMBindTexture2d
selects the unit and keeps X-Plane's own binding cache in step.

No GL context is needed: the renderer's `GL` module is replaced by a recording stub.
Run: python3 test_opengl_renderer.py"""
import os
import re
import unittest

import test_adapters as T
from imgui_bundle import imgui                              # XPPython3's ImGui (imgui-bundle's)

XP = T.XP
XPPY = os.path.join(T.XPPY, "xp_imgui")


class StubGL:
    def __init__(self):
        self.calls = []
        self.frame = 0

    def __getattr__(self, name):
        if name.startswith("GL_"):
            return abs(hash(name)) % 100000
        def record(*args, **kwargs):
            self.calls.append((self.frame, name, args))
        return record


GL = StubGL()
BINDS = []                                   # (frame, texture, unit) from xp.bindTexture2d
_next = [100]


def gen(n):
    _next[0] += 1
    return [_next[0]]


XP.generateTextureNumbers = gen
XP.bindTexture2d = lambda num, unit: BINDS.append((GL.frame, num, unit))
XP.setGraphicsState = lambda *a: None
XP.getWindowGeometry = lambda wid: (0, 300, 400, 0)

from XPPython3.xp_imgui.host import ImguiHost                       # noqa: E402
import XPPython3.xp_imgui.xprenderer_bundle as XR                   # noqa: E402

XR.GL = GL


class GLHost(ImguiHost):
    windowID = 7
    def displaySize(self): return 400.0, 300.0
    def panelOrigin(self): return 0.0, 300.0
    def callUserDraw(self): self.draw_fn()
    def hasInputFocus(self): return False
    def requestInputFocus(self, req): pass
    def translateImguiToBoxel(self, x, y): return int(x), int(300 - y)
    def boxelsToNative(self, x, y): return int(x), int(y)


def run(draw, frames):
    GL.calls.clear(); BINDS.clear(); GL.frame = 0
    h = GLHost(draw=None, contentType=XP.WindowContentTypeOpenGL, binding="bundle")
    h.draw_fn = draw
    for f in range(frames):
        GL.frame = f
        h.drawFrame()
        assert not h.stop, XP.logs[-1:]
    return h


class TestXplmBinding(unittest.TestCase):
    def test_source_never_calls_glBindTexture(self):
        for fn in ("xprenderer.py", "xprenderer_bundle.py"):
            with open(os.path.join(XPPY, fn)) as f:
                code = [ln for ln in f.read().splitlines() if not ln.lstrip().startswith("#")]
            bad = [ln for ln in code if re.search(r"\bglBindTexture\s*\(", ln)]
            self.assertEqual(bad, [], f"{fn} must bind with xp.bindTexture2d, not glBindTexture")

    def test_xppython3_renderer_binds_through_xplm_on_unit_zero(self):
        h = run(lambda: (imgui.text("hello"), imgui.button("b")), 4)
        self.assertEqual([c for c in GL.calls if c[1] == "glBindTexture"], [])
        self.assertTrue(BINDS, "textures must be bound through xp.bindTexture2d")
        self.assertEqual({u for _, _, u in BINDS}, {0}, "always texture unit 0")
        last_frame = max(f for f, _, _ in BINDS)
        frame_binds = [n for f, n, _ in BINDS if f == last_frame]
        self.assertGreaterEqual(len([n for n in frame_binds if n != 0]), 1, "draw commands bind the atlas")
        self.assertEqual(frame_binds[-1], 0, "the atlas is unbound when drawing is done")
        h.deleteHost()

    def test_every_draw_command_binds_even_in_steady_state(self):
        """After the first frames nothing changes in the atlas; the draw loop is then the ONLY binder."""
        h = run(lambda: imgui.text("steady"), 8)
        per_frame = {}
        for f, n, u in BINDS:
            per_frame.setdefault(f, []).append(n)
        self.assertTrue(any(n != 0 for n in per_frame[7]), "a steady-state frame must still bind the atlas via XPLM")
        h.deleteHost()

    def test_retired_textures_are_deleted_a_frame_later(self):
        def draw():
            imgui.text_unformatted("grow the atlas")
            for i in range(24):                                   # many sizes -> many baked glyphs -> atlas growth
                imgui.push_font(None, 8 + i * 2)
                imgui.text_unformatted("The quick brown fox jumps over the lazy dog 0123456789")
                imgui.pop_font()
        h = run(draw, 40)
        creates = [(f, a) for f, n, a in GL.calls if n == "glTexImage2D"]
        deletes = [f for f, n, a in GL.calls if n == "glDeleteTextures"]
        self.assertGreaterEqual(len(creates), 2, "the test text must make ImGui grow its atlas texture")
        self.assertTrue(deletes, "the old atlas texture must be deleted")
        self.assertGreater(min(deletes), creates[1][0], "deleted a frame after its replacement was created, not in the same frame")
        h.deleteHost()

    def test_shutdown_deletes_everything(self):
        h = run(lambda: imgui.text("bye"), 3)
        GL.calls.clear()
        h.deleteHost()
        self.assertTrue([c for c in GL.calls if c[1] == "glDeleteTextures"], "the atlas texture is released on delete")


class TestMarkdownAcrossWindows(unittest.TestCase):
    """Two windows drawing Markdown (imgee.markdown, with its bold / italic / tag fonts and badges) each
    draw with their own atlas texture: a window must never bind another window's texture."""
    def setUp(self):
        import imgee
        self.markdown = imgee.markdown

    def window(self, text):
        h = GLHost(draw=None, contentType=XP.WindowContentTypeOpenGL, binding="bundle")
        h.draw_fn = lambda: self.markdown.text(text)
        return h

    def frame(self, h, f):
        GL.frame = f
        del BINDS[:]
        h.drawFrame()
        assert not h.stop, XP.logs[-1:]
        return {n for _, n, _ in BINDS if n}

    def test_second_window_binds_only_its_own_texture(self):
        a = self.window("# Window A\n**bold** *italic* text")
        for f in range(6):
            self.frame(a, f)                                    # A has been running for a while
        b = self.window("# Window B\n**bold** <badge=info>tag</badge> *italic*")
        bound = {"A": set(), "B": set()}
        for f in range(6, 24):
            bound["A"] |= self.frame(a, f)
            bound["B"] |= self.frame(b, f)
        own_a, own_b = set(a.renderer._glTextures), set(b.renderer._glTextures)
        self.assertTrue(own_a and own_b and not (own_a & own_b))
        self.assertLessEqual(bound["B"], own_b, "window B must not draw with window A's atlas texture")
        self.assertLessEqual(bound["A"], own_a)
        a.deleteHost(); b.deleteHost()

    def test_closing_one_window_leaves_the_other_working(self):
        a = self.window("A **text**")
        b = self.window("B <badge=info>tag</badge> text")
        for f in range(6):
            self.frame(a, f); self.frame(b, f)
        a.deleteHost()
        for f in range(6, 14):
            self.assertTrue(self.frame(b, f), "B still draws, with its own texture")
        b.deleteHost()


if __name__ == "__main__":
    unittest.main(verbosity=2)
