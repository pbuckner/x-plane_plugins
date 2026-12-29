"""Headless tests for PI_ImgeeGallery.py: every example draws, is code ImGui Canvas accepts, and what is not shown.
Run: python3 test_gallery.py            (--missing: list the imgee functions which no example uses)"""
import ast
import re
import sys
import types
import unittest

import test_widgets as TL                          # fake xp with a real getSystemPath; Big host
import test_adapters as T
from imgui_bundle import imgui
import imgee
import PI_ImgeeGallery as G

CODE_WIDTH = 84                                    # characters which fit the code pane at the window's first size


def no_plugin(signature):                          # (an XPPython3 without I_PI_Devel)
    raise ValueError(signature)


T.XP.getPluginInstance = no_plugin


def run(draw, frames=3):
    h = TL.Big(lambda: draw(None, None), "bundle")               # (draw(windowID, refCon), as a window calls it)
    for _ in range(frames):
        h.drawFrame()
    assert not h.stop, T.XP.logs[-1:]
    h.deleteHost()


def functions():
    names = {n for n in dir(imgee) if callable(getattr(imgee, n)) and re.fullmatch(r"[a-z][a-z0-9_]*", n)}
    for sub in ("markdown", "timed_tooltip"):
        names |= {f"{sub}.{n}" for n in dir(getattr(imgee, sub)) if re.fullmatch(r"[a-z][a-z0-9_]*", n)
                  and callable(getattr(getattr(imgee, sub), n))}
    return names


def missing():
    code = "\n".join(G.example_code().values())
    return sorted(n for n in functions() if not re.search(r"imgee\." + re.escape(n) + r"\(", code))


class TestGallery(unittest.TestCase):
    def test_each_example_draws_in_the_gallery(self):
        gallery = G.Gallery()
        for item in G.EXAMPLES:
            with self.subTest(item.name):
                gallery.current = item
                run(gallery.draw)

    def test_the_code_shown_runs_by_itself_as_in_canvas(self):
        for item in G.EXAMPLES:
            if hasattr(item.cls, "code"):                              # (a whole plugin)
                continue
            with self.subTest(item.name):
                names = {"imgui": imgui, "imgee": imgee}               # (what ImGui Canvas gives it, and more)
                exec(G.example_code()[item.cls.__name__], names)       # pylint: disable=exec-used
                draw = names["draw"]
                self.assertEqual(draw.__code__.co_varnames[:draw.__code__.co_argcount], ("self", "windowID", "refCon"))
                state = types.SimpleNamespace()
                names["enable"](state)
                run(lambda windowID, refCon, d=draw, s=state: d(s, windowID, refCon))

    def test_each_example_is_described_and_its_code_fits(self):
        names = [e.cls.__name__ for e in G.EXAMPLES]
        self.assertEqual(len(names), len(set(names)))
        for item in G.EXAMPLES:
            with self.subTest(item.name):
                self.assertTrue(item.cls.__doc__)
                code = G.example_code()[item.cls.__name__]
                ast.parse(code)
                self.assertLessEqual(max(map(len, code.splitlines())), CODE_WIDTH)

    def test_open_in_canvas(self):
        self.assertIsNone(G.Gallery().open_in_canvas)                  # not available: no button
        opened = []
        devel = types.SimpleNamespace(openInImguiCanvas=lambda code, name: opened.append((code, name)))
        T.XP.getPluginInstance = {"xppython3.devel": devel}.__getitem__
        clicked = imgee.icon_button
        try:
            gallery = G.Gallery()
            imgee.icon_button = lambda label, *args, **kwargs: label == "Open in Canvas"
            for cls in (G.Knob, G.Plugin):                             # (a whole plugin has no button)
                gallery.current = next(e for e in G.EXAMPLES if e.cls is cls)
                run(gallery.draw, frames=1)
        finally:
            imgee.icon_button = clicked
            T.XP.getPluginInstance = no_plugin
        self.assertEqual(opened, [(G.example_code()["Knob"], "Knob")])

    def test_settings_starts_with_nothing_changed(self):
        settings = G.Settings()
        settings.enable()
        run(settings.draw)
        self.assertEqual(settings.settings, settings.defaults)

    def test_the_whole_plugin(self):
        names = {}
        exec(G.Plugin.code, names)                                     # pylint: disable=exec-used
        plugin = names["PythonInterface"]()
        self.assertEqual(len(plugin.XPluginStart()), 3)
        plugin.volume = 0.5
        run(plugin.draw)
        self.assertEqual(G.example_code()["Plugin"], G.Plugin.code)

    def test_search(self):
        gallery = G.Gallery()
        for text, count in (("", len(G.EXAMPLES)), ("reset_button", 1), ("KNOB dimmer", 1), ("no such thing", 0)):
            gallery.search = text
            self.assertEqual(len([e for e in G.EXAMPLES if gallery.found(e)]), count, text)


if __name__ == "__main__":
    if "--missing" in sys.argv:
        print("\n".join(missing()), f"\n{len(missing())} of {len(functions())} functions are in no example")
    else:
        unittest.main()
