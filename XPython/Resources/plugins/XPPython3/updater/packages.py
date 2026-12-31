"""The python packages installed for XPPython3, for the PIP Package Installer window: which there are, which need
which, and which have a newer version.

pip and python are run in the background, and asked about once a frame (poll()), so X-Plane never waits for them.
"""
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import time
from typing import Self, Callable, NamedTuple, Optional
from XPPython3 import xp
from XPPython3.utils import xp_pip

# Those XPPython3 comes with: only installing it again, or Install, brings them back ...
SHIPPED = ('pip', 'imgui', 'pyopengl', 'requests', 'certifi', 'idna', 'urllib3') + (
    () if sys.platform == 'darwin' else ('setuptools', 'wheel'))
# ... and those I_PI_FirstTime looks for at every start, and installs if they are missing (tests/test_packages.py
# compares them). What either needs in turn is XPPython3's too.
REQUIRED = ('numpy', 'freetype-py', 'pillow', 'charset-normalizer', 'cryptography', 'imgee')
# Without these the PIP Package Installer cannot be opened, or cannot install.
VITAL = ('pip', 'imgui', 'pyopengl')

UPDATER, FIRST_TIME = 'XPPython3.I_PI_Updater', 'XPPython3.I_PI_FirstTime'

# Run by XPPython3's python, as pip is, with the folders to look for plugins in: what pip would list, and what is
# known of each package; and which plugins import what.
LIST = r"""
import ast, json, os, sys, warnings
from importlib import metadata
from pip._vendor.packaging.requirements import Requirement
warnings.simplefilter('ignore')                          # (about the plugins' code)

modules = {}
for module, names in metadata.packages_distributions().items():
    for name in names:
        modules.setdefault(name, set()).add(module)

found = []
for dist in metadata.distributions():
    info = dist.metadata
    if not info['Name']:
        continue
    requires = []
    for text in dist.requires or []:
        try:
            r = Requirement(text)
            if r.marker is None or r.marker.evaluate({'extra': ''}):
                requires.append(r.name)
        except Exception:
            pass
    urls = {}
    for text in info.get_all('Project-URL') or []:
        label, _, url = text.partition(',')
        urls[label.strip().lower().replace(' ', '')] = url.strip()
    home = info['Home-page'] or ''
    for label in ('homepage', 'home', 'repository', 'source', 'sourcecode', 'github', 'documentation'):
        home = home if home.startswith('http') else urls.get(label, '')
    try:
        when = os.stat(os.path.join(str(dist._path), 'METADATA')).st_mtime
    except (AttributeError, OSError):
        when = None
    try:
        source = json.loads(dist.read_text('direct_url.json') or '{}').get('url', '')
    except ValueError:
        source = ''
    found.append({'name': info['Name'], 'version': dist.version, 'requires': requires, 'when': when,
                  'summary': info['Summary'] or '', 'home': home, 'source': source,
                  'requested': dist.read_text('REQUESTED') is not None,
                  'modules': sorted(modules.get(info['Name'], ()))})

def plugin(path):
    # The plugin a file belongs to: what is in PythonPlugins, or in a folder there (disabled, samples ...)
    parts = path.split(os.sep)
    at = len(parts) - 1 - parts[::-1].index('PythonPlugins')
    inside, folder = parts[at + 1:], ''
    while len(inside) > 1 and not inside[0].startswith('PI_'):
        folder = folder or inside[0]
        inside = inside[1:]
    name = inside[0][:-3] if inside[0].endswith('.py') else inside[0]
    return name + (' (in %s)' % folder if folder else '')

used = {}
for root in sys.argv[1:]:
    for folder, folders, files in os.walk(root):
        folders[:] = [f for f in folders if f not in ('__pycache__', 'site-packages', 'XPPython3', 'node_modules')
                      and not f.startswith('.')]
        if 'PythonPlugins' not in folder.split(os.sep):
            continue
        for name in files:
            if not name.endswith('.py'):
                continue
            path = os.path.join(folder, name)
            try:
                if os.path.getsize(path) > 3000000:
                    continue
                with open(path, 'rb') as f:
                    tree = ast.parse(f.read())
            except Exception:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
                    names = [node.module]
                else:
                    continue
                for n in names:
                    used.setdefault(n.split('.')[0], set()).add(plugin(path))
print(json.dumps({'packages': found, 'used': {k: sorted(v) for k, v in used.items()}}))
"""


def normalize(name: str) -> str:
    """A package's name as pip compares them: PyOpenGL is pyopengl, charset_normalizer is charset-normalizer."""
    return re.sub(r'[-_.]+', '-', name).lower()


class Package(NamedTuple):
    name: str
    version: str
    own: bool = False                                    # XPPython3's: SHIPPED, REQUIRED, and what they need
    needed_by: tuple[str, ...] = ()                      # the installed packages which require it
    used_by: tuple[str, ...] = ()                        # the plugins which import it
    by: str = ''                                         # the plugin (module) which had it installed, if known
    requested: bool = False                              # it was asked for: not installed for another package only
    summary: str = ''
    home: str = ''
    source: str = ''                                     # where from, if not pypi.org
    when: Optional[float] = None                         # installed, or upgraded

    @property
    def key(self: Self) -> str:
        return normalize(self.name)

    @property
    def vital(self: Self) -> bool:
        return self.key in VITAL

    def installed(self: Self) -> str:
        """When, and where from."""
        text = ''
        if self.when is not None:
            t = time.localtime(self.when)
            text = f"Installed {t.tm_mday} {time.strftime('%B %Y, %H:%M', t)}"
        if self.source:
            place = "a file" if self.source.startswith('file:') else re.sub(r'^(git\+)?[a-z]+://([^/@]*@)?|\.git$', '', self.source)
            text = f"{text or 'Installed'} from {place}"
        return text

    def origin(self: Self) -> str:
        """How it came to be here."""
        if self.key in REQUIRED:
            return "XPPython3 needs it: looks for it each time X-Plane starts, and installs it if it is missing."
        if self.key in SHIPPED:
            return "Came with XPPython3."
        if self.own and self.needed_by:
            return f"Installed because {' and '.join(self.needed_by[:3])} needs it."
        if self.by == UPDATER:
            return "Installed in this window."
        if self.by:
            return f"Installed by {self.by.split('.')[-1]}."
        if self.needed_by and not self.requested:
            return f"Installed because {' and '.join(self.needed_by[:3])} needs it."
        if self.requested:
            return "Installed on request: by a plugin, or in this window."
        return "Installed for another package, which is no longer here."

    def warning(self: Self) -> str:
        """What removing it may do."""
        if self.key in REQUIRED:
            return "Comes back when X-Plane next starts."
        if self.own:
            return "Not put back: you must install it again."
        parts = [', '.join(names) for names in (self.used_by, self.needed_by) if names]
        if parts:
            return f"used by {', '.join(parts)}"
        return "no plugin found using it"


class Background:
    """A command being run: poll() it."""

    def __init__(self: Self, args: list[str], done: Callable[[Optional[int], str, str], None]) -> None:
        """done(exit status -- None: it could not be run --, its output, its errors), once, from poll()."""
        self.done = done
        self.out = tempfile.TemporaryFile()              # pylint: disable=consider-using-with
        self.err = tempfile.TemporaryFile()              # pylint: disable=consider-using-with
        self.process: Optional[subprocess.Popen] = None
        self.failure = ''
        try:
            mode = os.stat(xp.pythonExecutable).st_mode  # (as xp_pip: an unzipped python may not be executable)
            if not mode & stat.S_IXUSR:
                os.chmod(xp.pythonExecutable, mode | stat.S_IXUSR | stat.S_IXGRP)
            flags = {'creationflags': 0x08000000} if sys.platform == 'win32' else {}   # CREATE_NO_WINDOW
            self.process = subprocess.Popen(             # pylint: disable=consider-using-with
                [xp.pythonExecutable, '-s'] + args, stdin=subprocess.DEVNULL, stdout=self.out, stderr=self.err,
                env={**os.environ, 'PYTHONIOENCODING': 'utf-8'}, **flags)  # type: ignore[call-overload]
        except OSError as e:
            self.failure = str(e)

    def poll(self: Self) -> bool:
        """Whether it is still running; when it no longer is, done() has been called."""
        returncode = None
        if self.process is not None:
            returncode = self.process.poll()
            if returncode is None:
                return True
        texts = []
        for f in (self.out, self.err):
            f.seek(0)
            texts.append(f.read().decode('utf-8', 'replace'))
            f.close()
        self.done(returncode, texts[0], texts[1] or self.failure)
        return False

    def stop(self: Self) -> None:
        if self.process is not None and self.process.poll() is None:
            self.process.kill()
            self.process.wait()
        self.out.close()
        self.err.close()


class Packages:
    def __init__(self: Self) -> None:
        self.installed: Optional[list[Package]] = None   # None: not known yet
        self.newer: dict[str, str] = {}                  # {normalized name: the newest version}
        self.error = ''
        self.checked = False                             # for newer versions, successfully
        self.restart = False                             # one which was there has changed: it may be in use
        self._listing: Optional[Background] = None
        self._checking: Optional[Background] = None

    @property
    def checking(self: Self) -> bool:
        return self._checking is not None

    def refresh(self: Self) -> None:
        """List what is installed (again)."""
        if self._listing is not None:
            self._listing.stop()                         # (it may have missed the latest change)
        self._listing = Background(['-c', LIST] + self.pluginFolders(), self._listed)

    @staticmethod
    def pluginFolders() -> list[str]:
        """Where there may be python plugins: everyone's, and the aircraft's."""
        root = xp.getSystemPath()
        return [os.path.join(root, 'Resources', 'plugins', 'PythonPlugins'), os.path.join(root, 'Aircraft')]

    def check(self: Self) -> None:
        """Ask PyPI for newer versions."""
        if self._checking is None:
            self.error = ''
            # (without a network pip only warns, "Retrying ...", and lists nothing: with no retries, not even that)
            self._checking = Background(['-m', 'pip', 'list', '--outdated', '--format=json',
                                         '--disable-pip-version-check', '--retries', '1', '--timeout', '10'],
                                        self._outdated)

    def poll(self: Self) -> None:
        if self._listing is not None and not self._listing.poll():
            self._listing = None
        if self._checking is not None and not self._checking.poll():
            self._checking = None

    def stop(self: Self) -> None:
        for running in (self._listing, self._checking):
            if running is not None:
                running.stop()
        self._listing = self._checking = None

    def _listed(self: Self, returncode: Optional[int], out: str, err: str) -> None:
        try:
            if returncode != 0:
                raise ValueError(f"status {returncode}")
            found = json.loads(out)
            self.setInstalled(found['packages'], found['used'], xp_pip.readRecords())
        except (ValueError, KeyError, TypeError) as e:
            self.error = "Could not list the installed packages: see XPPython3 log file."
            xp.log(f"Listing the installed packages failed: {e}\n{err}")

    def _outdated(self: Self, returncode: Optional[int], out: str, err: str) -> None:
        try:
            if returncode != 0:
                raise ValueError(f"status {returncode}")
            newer = {normalize(p['name']): p['latest_version'] for p in json.loads(out)}
        except (ValueError, KeyError, TypeError) as e:
            self.error = "Could not check for updates: see XPPython3 log file."
            xp.log(f"Checking for newer packages failed: {e}\n{err}")
            return
        if not newer and 'Retrying' in err:
            self.error = "Could not check for updates: no connection to pypi.org."
            return
        self.newer = newer
        self.checked = True

    def setInstalled(self: Self, found: list[dict], used: dict[str, list[str]], records: dict) -> None:
        """found, used: LIST's (used: {module: [the plugins which import it]}); records: xp_pip.readRecords()."""
        packages: dict[str, dict] = {}
        for item in found:                               # (the first is the one python imports)
            packages.setdefault(normalize(item['name']), item)
        requires = {key: {normalize(r) for r in item['requires']} for key, item in packages.items()}

        own: set[str] = set()
        waiting = list(SHIPPED + REQUIRED)
        while waiting:
            key = waiting.pop()
            if key in packages and key not in own:
                own.add(key)
                waiting += requires[key]

        # One which was here and has changed, or gone: python may have imported it already
        for package in self.installed or []:
            if packages.get(package.key, {}).get('version') != package.version:
                self.restart = True
                self.newer.pop(package.key, None)

        self.installed = []
        for key, item in packages.items():
            record = records.get(key, {})
            self.installed.append(Package(
                item['name'], item['version'], key in own,
                needed_by=tuple(sorted((packages[k]['name'] for k in packages if key in requires[k] and k != key),
                                       key=str.lower)),
                used_by=tuple(sorted({plugin for module in item['modules'] for plugin in used.get(module, ())})),
                # (not if it has been replaced since, by pip itself)
                by=record.get('by', '') if record.get('version') == item['version'] else '',
                requested=item['requested'], summary=item['summary'], home=item['home'], source=item['source'],
                when=item['when']))
        self.installed.sort(key=lambda p: (p.own, p.key))   # XPPython3's own last

    def newest(self: Self, package: Package) -> Optional[str]:
        """The version it can be upgraded to, if there is a newer one -- and it is not XPPython3's to choose, nor
        from elsewhere: pypi.org's may be something else than, say, that plugin author's own on GitHub."""
        return None if package.own or package.source else self.newer.get(package.key)
