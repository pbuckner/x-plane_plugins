from XPPython3 import xp
from typing import Optional, Any
import re
import json
import tempfile
import os
import queue
import threading
import stat
import subprocess
from collections.abc import Callable
from XPPython3.ui.popups import ScrollingPopup
from pip._vendor.packaging.version import Version
from pip._vendor.packaging.requirements import Requirement


# this is no longer used. By specifying 'target' we don't properly get pip list to update.:
# # location where we want PIP to install packages. Relative to X-Plane directory
# PKG_DIR = {
#     'linux': 'Resources/plugins/XPPython3/lin_x64/python3.12/lib/python3.12/dist-packages',
#     'win32': 'Resources/plugins/XPPython3/win_x64/Lib/site-packages',
#     'darwin': 'Resources/plugins/XPPython3/mac_x64/python3.12/lib/python3.12/site-packages',
# }


def load_requirements(requirements: Optional[list | str] = None, force: bool = False,
                      start_message: Optional[str] = None, end_message: Optional[str] = None) -> bool:
    if not requirements:
        return False
    requirements = [requirements,] if isinstance(requirements, str) else requirements
    if start_message is None:
        start_message = "Checking and updating required python packages.\n"
    if end_message is None:
        end_message = "\nThis information has been added to XPPython3 log file."

    # target = PKG_DIR[sys.platform]
    mode = os.stat(xp.pythonExecutable).st_mode
    if not mode & stat.S_IXUSR:
        os.chmod(xp.pythonExecutable, mode | stat.S_IXUSR | stat.S_IXGRP)

    if not force:
        cmd = [xp.pythonExecutable,
               '-s', '-m', 'pip', 'list']
        installed: dict = {}
        with subprocess.Popen(cmd,
                              stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,
                              bufsize=-1,
                              encoding='utf-8',
                              universal_newlines=True) as sub:
            if sub.stdout is not None:
                for line in sub.stdout:
                    try:
                        module, version_str = re.split(' +', line)
                        if module == 'Package' or module.startswith('---'):
                            continue
                        installed[module] = Version(version_str)
                    except ValueError:
                        pass
        needed: list[str] = []
        for req in requirements:
            require = Requirement(req)
            if require.name not in installed:
                needed.append(req)
                xp.log(f"xp_pip needs {require.name} which is not yet installed.")
                force = True
            elif not list(require.specifier.filter([installed[require.name], ])):
                needed.append(req)
                xp.log(f"xp_pip found {require.name} version {str(installed[require.name])} needs to install version {str(require.specifier)}")
                force = True

    if force:
        with tempfile.NamedTemporaryFile(delete=False) as fp:
            fp.write("\n".join(needed).encode('utf-8'))
            tmp_file = fp.name
        cmd = [xp.pythonExecutable,
               '-s', '-m', 'pip', 'install', '--no-warn-script-location',
               # '--target', target,
               '--upgrade',
               '-r', tmp_file,
               ]
        startPipCall(cmd, {'start': start_message, 'end': end_message}, temp_file=tmp_file)
        return True
    else:
        return False


def load_packages(packages: Optional[list | str] = None, start_message: Optional[str] = None, end_message: Optional[str] = None,
                  on_done: Optional[Callable[[Optional[int]], None]] = None) -> bool:
    """Install (or upgrade) the given python package(s) using pip.

    packages may be a single package name/specifier string, or a list of them,
    e.g., 'numpy' or ['numpy', 'requests>=2.30'].

    pip runs asynchronously in a background thread; its output is displayed in a
    "PIP Output" popup window and copied to the XPPython3 log when complete.
    start_message / end_message, if provided, are displayed before / after pip output.
    on_done, if provided, is called when pip has ended, with its exit status: 0 if it
    succeeded, None if it could not be run.

    Returns False if no packages were provided, True once pip has been started.
    (True does not indicate the install succeeded.)
    """
    if not packages:
        return False
    packages = [packages,] if isinstance(packages, str) else packages
    if start_message is None:
        start_message = ""
    if end_message is None:
        end_message = "This information has been added to XPPython3 log file."

    # target = PKG_DIR[sys.platform]
    mode = os.stat(xp.pythonExecutable).st_mode
    if not mode & stat.S_IXUSR:
        os.chmod(xp.pythonExecutable, mode | stat.S_IXUSR | stat.S_IXGRP)
    cmd = [xp.pythonExecutable,
           '-s', '-m', 'pip', 'install', '--no-warn-script-location',
           '--upgrade',
           # '--target', target,
           ] + packages
    startPipCall(cmd, {'start': start_message, 'end': end_message}, temp_file=None, on_done=on_done)
    return True


def remove_packages(packages: Optional[list | str] = None, start_message: Optional[str] = None, end_message: Optional[str] = None,
                    on_done: Optional[Callable[[Optional[int]], None]] = None) -> bool:
    """Uninstall the given python package(s) using pip.

    packages may be a single package name string, or a list of them,
    e.g., 'numpy' or ['numpy', 'requests']. Uninstall is not confirmed (--yes).

    pip runs asynchronously in a background thread; its output is displayed in a
    "PIP Output" popup window and copied to the XPPython3 log when complete.
    start_message / end_message, if provided, are displayed before / after pip output.
    on_done, if provided, is called when pip has ended, with its exit status: 0 if it
    succeeded, None if it could not be run.

    Returns False if no packages were provided, True once pip has been started.
    (True does not indicate the packages were removed.)
    """
    if not packages:
        return False
    packages = [packages,] if isinstance(packages, str) else packages
    if start_message is None:
        start_message = ""
    if end_message is None:
        end_message = "This information has been added to XPPython3 log file."

    mode = os.stat(xp.pythonExecutable).st_mode
    if not mode & stat.S_IXUSR:
        os.chmod(xp.pythonExecutable, mode | stat.S_IXUSR | stat.S_IXGRP)
    cmd = [xp.pythonExecutable,
           '-s', '-m', 'pip', 'uninstall', '--yes',
           ] + packages
    startPipCall(cmd, {'start': start_message, 'end': end_message}, temp_file=None, on_done=on_done)
    return True


def list_packages() -> list[tuple[str, str]]:
    """Return list of (package_name, version) for currently installed packages.
    Runs synchronously; returns empty list on error."""
    mode = os.stat(xp.pythonExecutable).st_mode
    if not mode & stat.S_IXUSR:
        os.chmod(xp.pythonExecutable, mode | stat.S_IXUSR | stat.S_IXGRP)
    cmd = [xp.pythonExecutable,
           '-s', '-m', 'pip', 'list', '--format=json', '--disable-pip-version-check']
    try:
        result = subprocess.run(cmd, capture_output=True, encoding='utf-8', check=True)
        return [(p['name'], p['version']) for p in json.loads(result.stdout)]
    except (subprocess.CalledProcessError, PermissionError, FileNotFoundError, ValueError, KeyError) as e:
        xp.log(f"xp_pip list_packages failed: {e}")
        return []


_running: list[Any] = []                                 # the pip calls under way (their threads)


def isRunning() -> bool:
    """Whether pip is installing or removing packages now: one being installed should not be imported yet."""
    return any(thread.is_alive() for thread in _running)


DONE = '[DONE]'                                          # pip()'s last item in the queue: (DONE, pip's exit status)


def outputWindow() -> Any:
    """The "PIP Output" window. If it cannot be opened, the older one: packages are to be installed all the same
    (they may be what is missing)."""
    try:
        # (here, not above: updater imports this module)
        from XPPython3.updater.pip_output import PipOutput  # pylint: disable=import-outside-toplevel
        window: Any = PipOutput()
        window.open()
        return window
    except Exception as e:  # pylint: disable=broad-except
        xp.log(f"xp_pip: could not open the PIP Output window, using a simpler one: {type(e).__name__}: {e}")
        return ScrollingPopup("PIP Output", 100, 400, 600, 100)


def recordsFile() -> str:
    """Which plugin asked for which package, which pip does not keep: {name: {'by': plugin module, 'version'}}."""
    return os.path.join(xp.getSystemPath(), 'Output', 'preferences', 'xppython3_packages.json')


def readRecords() -> dict:
    try:
        with open(recordsFile(), encoding='utf-8') as fp:
            records = json.load(fp)
        return records if isinstance(records, dict) else {}
    except (OSError, ValueError):
        return {}


def recordInstalled(report: str, by: str) -> None:
    """report: the file pip wrote (--report), listing what it has installed."""
    try:
        with open(report, encoding='utf-8') as fp:
            installed = json.load(fp)['install']
        records = readRecords()
        for item in installed:
            if not item.get('requested'):                # (there because another package needs it)
                continue
            name = re.sub(r'[-_.]+', '-', item['metadata']['name']).lower()
            asked = by
            if by == 'XPPython3.I_PI_Updater':           # upgraded in our window: still that plugin's
                asked = records.get(name, {}).get('by', by)
            records[name] = {'by': asked, 'version': item['metadata']['version']}
        with open(recordsFile(), 'w', encoding='utf-8') as fp:
            json.dump(records, fp, indent=1, sort_keys=True)
    except Exception as e:  # pylint: disable=broad-except   (nothing depends on it)
        xp.log(f"xp_pip: could not record what was installed: {type(e).__name__}: {e}")


def startPipCall(cmd: Optional[list] = None, msgs: Optional[dict] = None, temp_file: Optional[str] = None,
                 on_done: Optional[Callable[[Optional[int]], None]] = None) -> None:
    all_msgs = {'start': None, 'end': None}
    all_msgs.update(msgs or {})

    report = None
    if cmd and 'install' in cmd:
        with tempfile.NamedTemporaryFile(delete=False, suffix='.json') as fp:
            report = fp.name
        at = cmd.index('install') + 1
        cmd = cmd[:at] + ['--report', report] + cmd[at:]

    pip_output_popup = outputWindow()
    q: queue.Queue = queue.Queue()

    if all_msgs['start']:
        for msg_line in all_msgs['start'].split('\n'):
            q.put(msg_line)

    t = threading.Thread(name="pip", target=pip, args=[cmd, q])
    _running[:] = [thread for thread in _running if thread.is_alive()] + [t]
    t.start()
    pipWindowLoopID = xp.createFlightLoop(pipWindowLoop,
                                          refCon={'q': q,
                                                  'popup': pip_output_popup,
                                                  'msgs': all_msgs,
                                                  'tempfile': temp_file,
                                                  'report': report,
                                                  'by': xp.getSelfModuleName(),
                                                  'on_done': on_done})
    xp.scheduleFlightLoop(pipWindowLoopID, -1)


def pipWindowLoop(_since: float, _elapsed: float, _counter: float, refCon: Any) -> int:
    q = refCon['q']
    pip_output_popup = refCon['popup']
    msgs = refCon['msgs']
    while True:
        try:
            line = q.get_nowait()
        except queue.Empty:
            return -10  # Check again in 10 frames
        if isinstance(line, tuple):                      # (DONE, returncode)
            returncode = line[1]
            pip_output_popup.add(" -- [Completed] --" if returncode == 0 else " -- [Failed] --")
            for i in pip_output_popup.get_data():
                xp.log(f"PIP>> {i}")
            if msgs['end']:
                for msg_line in msgs['end'].split('\n'):
                    pip_output_popup.add(msg_line)
            if refCon['report'] and returncode == 0:
                recordInstalled(refCon['report'], refCon['by'])
            for name in (refCon['tempfile'], refCon['report']):
                if name:
                    try:
                        os.unlink(name)
                    except (PermissionError, FileNotFoundError):
                        pass
            if hasattr(pip_output_popup, 'finished'):
                pip_output_popup.finished(returncode)
            if refCon['on_done']:
                refCon['on_done'](returncode)
            return 0
        pip_output_popup.add(line)


def pip(cmd, q):
    xp.log(f"Doing {' '.join(cmd)}")
    q.put(f"$ {' '.join(cmd)}")
    returncode = None
    try:
        with subprocess.Popen(cmd,
                              stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,
                              bufsize=1,
                              encoding='utf-8',
                              universal_newlines=True) as sub:
            for line in sub.stdout:
                if line[-1] == '\n':
                    line = line[:-1]
                q.put(line)
        returncode = sub.returncode
        xp.log("All done")
    except PermissionError:
        q.put(f"Error: {cmd[0]} does not have executable permission.")
    except FileNotFoundError:
        q.put(f"Error: {cmd[0]} not found.")
    finally:
        q.put((DONE, returncode))
