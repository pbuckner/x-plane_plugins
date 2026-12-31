"""Headless tests for updater/packages.py, the PIP Package Installer window's list. Run: python3 test_packages.py

No X-Plane and no network; the module comes from this repo, and needs only the fake `xp` below.
"""
import ast
import importlib.util
import os
import re
import sys
import tempfile
import time
import types
import unittest

XPPY = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Resources", "plugins", "XPPython3")

xp = types.ModuleType("XPPython3.xp")
xp.pythonExecutable = sys.executable                     # type: ignore[attr-defined]
xp.logs = []                                             # type: ignore[attr-defined]
xp.log = xp.logs.append                                  # type: ignore[attr-defined]
xp.getSystemPath = lambda: "/no/such/folder"             # type: ignore[attr-defined]
package = types.ModuleType("XPPython3")
utils = types.ModuleType("XPPython3.utils")
utils.xp_pip = types.SimpleNamespace(readRecords=dict)   # type: ignore[attr-defined]
package.xp = xp                                          # type: ignore[attr-defined]
sys.modules.update({"XPPython3": package, "XPPython3.xp": xp, "XPPython3.utils": utils})
spec = importlib.util.spec_from_file_location("packages", os.path.join(XPPY, "updater", "packages.py"))
packages = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packages)



def item(name, version, requires=(), **more):
    return {"name": name, "version": version, "requires": list(requires), "when": None, "summary": "", "home": "",
            "source": "", "requested": True, "modules": [name.lower()], **more}


FOUND = [item("numpy", "2.2.1"), item("requests", "2.31.0", ["certifi", "charset_normalizer"]), item("certifi", "1"),
         item("charset-normalizer", "3"), item("pytz", "2025.2"), item("Serial", "0.1", ["future"]),
         item("future", "1.0", requested=False), item("imgee", "1.8", ["imgui_bundle"]), item("imgui-bundle", "1.93")]
USED = {"pytz": ["PI_b", "PI_a (in disabled)"]}


class TestPackages(unittest.TestCase):
    def setUp(self):
        self.p = packages.Packages()
        self.p.setInstalled(FOUND, USED, {})

    def get(self, name):
        return next(p for p in self.p.installed if p.name == name)

    def test_own_covers_first_time_requirements(self):
        """Whatever I_PI_FirstTime installs must not be removable."""
        with open(os.path.join(XPPY, "I_PI_FirstTime.py"), encoding="utf-8") as f:
            texts = [n.value for n in ast.walk(ast.parse(f.read()))
                     if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        names = {re.split("[=><]", t)[0] for t in texts if re.fullmatch(r"[A-Za-z0-9_-]+[=><]=[\w.]+", t)}
        self.assertIn("numpy", names)
        self.assertIn("imgee", names)
        self.assertEqual({packages.normalize(n) for n in names}, set(packages.REQUIRED))

    def test_own_includes_what_it_needs_and_is_last(self):
        self.assertEqual([(p.name, p.own) for p in self.p.installed],
                         [("future", False), ("pytz", False), ("Serial", False), ("certifi", True),
                          ("charset-normalizer", True), ("imgee", True), ("imgui-bundle", True), ("numpy", True), ("requests", True)])

    def test_needed_by(self):
        self.assertEqual(self.get("future").needed_by, ("Serial", ))
        self.assertEqual(self.get("pytz").needed_by, ())

    def test_newer(self):
        self.p._outdated(0, '[{"name": "PyTZ", "latest_version": "2026.1"}, {"name": "numpy", "latest_version": "9"}]', "")
        self.assertEqual(self.p.newest(self.get("pytz")), "2026.1")
        self.assertIsNone(self.p.newest(self.get("numpy")), "XPPython3's own is not offered")
        self.assertTrue(self.p.checked)

    def test_no_connection_is_not_up_to_date(self):
        self.p._outdated(0, "[]", "WARNING: Retrying (Retry(total=0, ...")
        self.assertFalse(self.p.checked)
        self.assertIn("no connection", self.p.error)
        self.p._outdated(1, "", "boom")
        self.assertFalse(self.p.checked)

    def test_restart_only_if_one_which_was_there_changed(self):
        self.p.newer = {"pytz": "2026.1"}
        self.p.setInstalled(FOUND + [item("six", "1.17")], USED, {})
        self.assertFalse(self.p.restart, "a new one can be imported at once")
        self.p.setInstalled([{**i, "version": "2026.1"} if i["name"] == "pytz" else i for i in FOUND], USED, {})
        self.assertTrue(self.p.restart)
        self.assertIsNone(self.p.newest(self.get("pytz")))

    def test_not_upgraded_from_elsewhere(self):
        self.p.setInstalled([item("pytz", "1", source="git+https://github.com/x/pytz.git")], {}, {})
        self.p.newer = {"pytz": "2"}
        self.assertIsNone(self.p.newest(self.get("pytz")), "pypi.org's may be something else")
        self.assertIn("from github.com/x/pytz", self.get("pytz").installed())

    def test_origin(self):
        records = {"pytz": {"by": "PythonPlugins.PI_a.PI_a", "version": "2025.2"}}
        self.p.setInstalled(FOUND, USED, records)
        self.assertEqual(self.get("pytz").origin(), "Installed by PI_a.")
        records["pytz"]["version"] = "1"
        self.p.setInstalled(FOUND, USED, records)
        self.assertIn("on request", self.get("pytz").origin(), "replaced since: no longer known")
        self.assertIn("Serial needs it", self.get("future").origin())
        self.assertIn("Came with", self.get("requests").origin())
        self.assertIn("each time X-Plane starts", self.get("numpy").origin())
        self.assertIn("imgee needs it", self.get("imgui-bundle").origin())

    def test_warning(self):
        self.assertIn("PI_a (in disabled), PI_b", self.get("pytz").warning())
        self.assertIn("used by Serial", self.get("future").warning())
        self.assertIn("no plugin found", self.get("Serial").warning())
        self.assertIn("Comes back", self.get("imgee").warning())
        self.assertIn("Not put back", self.get("imgui-bundle").warning(), "only imgee is looked for")
        self.assertIn("Not put back", self.get("certifi").warning())

    def test_finds_the_plugins(self):
        with tempfile.TemporaryDirectory() as root:
            folder = os.path.join(root, "Resources", "plugins", "PythonPlugins")
            aircraft = os.path.join(root, "Aircraft", "Mine", "plugins", "PythonPlugins")
            for path, code in ((os.path.join(folder, "PI_one.py"), "import pip.x, os"),
                               (os.path.join(folder, "PI_two", "lib", "a.py"), "def f():\n    from pip import y"),
                               (os.path.join(folder, "disabled", "PI_three.py"), "import pip"),
                               (os.path.join(aircraft, "PI_four.py"), "import pip"),
                               (os.path.join(folder, "PI_not.py"), "from . import pip\n# import pip"),
                               (os.path.join(folder, "PI_bad.py"), "import pip ("),
                               (os.path.join(root, "Aircraft", "other.py"), "import pip")):
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(code)
            xp.getSystemPath = lambda: root
            self.p = packages.Packages()
            self.p.refresh()
            self.run_until_done()
        self.assertEqual(self.p.error, "", xp.logs[-1:])
        self.assertEqual(self.get("pip").used_by, ("PI_four", "PI_one", "PI_three (in disabled)", "PI_two"))
        self.assertIsNotNone(self.get("pip").when)

    def run_until_done(self):
        end = time.monotonic() + 30
        while self.p._listing is not None and time.monotonic() < end:
            self.p.poll()
            time.sleep(0.01)
        self.assertIsNone(self.p._listing)

    def test_lists_this_python(self):
        self.p = packages.Packages()
        self.p.refresh()
        self.p.refresh()                                 # (the first is given up)
        self.run_until_done()
        self.assertEqual(self.p.error, "", xp.logs[-1:])
        self.assertTrue(self.get("pip").own)

    def test_no_python(self):
        xp.pythonExecutable = "/no/such/python"
        try:
            self.p = packages.Packages()
            self.p.refresh()
            self.run_until_done()
        finally:
            xp.pythonExecutable = sys.executable
        self.assertIsNone(self.p.installed)
        self.assertIn("Could not list", self.p.error)


if __name__ == "__main__":
    unittest.main(verbosity=2)
