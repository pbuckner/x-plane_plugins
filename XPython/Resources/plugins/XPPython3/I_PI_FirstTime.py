from typing import Self, Any, Optional, List
import shutil
import os
from pip._vendor.packaging import tags
from XPPython3 import xp
from XPPython3.utils import samples, xp_pip
from XPPython3.scriptupdate import Version, VersionUnknownException
from XPPython3.xp_typing import XPLMFlightLoopID


# ImGui and ImGee, for xp_imgui windows: the imgee package, which requires the one imgui-bundle release it is built
# for (pip installs both). An exact version: test a new one in X-Plane before requiring it here.
IMGEE = 'imgee==1.7.1.2'
# The platforms imgee (and imgui-bundle) have ready-made wheels for. Elsewhere (an Intel Mac, X-Plane under Rosetta,
# macOS before 14, an old Linux) there is nothing to install -- and a failure would stop the other packages too:
# they are all installed by one pip command.
IMGEE_WHEELS = {'cp312-cp312-macosx_14_0_arm64', 'cp312-cp312-manylinux_2_28_x86_64', 'cp312-cp312-win_amd64'}


def has_imgee_wheel() -> bool:
    return any(str(tag) in IMGEE_WHEELS for tag in tags.sys_tags())


class PythonInterface:
    def __init__(self: Self) -> None:
        # touch_file stores most recently _executed_ version, which may differ from newly installed version
        self.touch_file = os.path.normpath(os.path.join(xp.getSystemPath(), xp.INTERNALPLUGINSPATH, '.firstTimeComplete'))
        self.version_file = os.path.normpath(os.path.join(xp.getSystemPath(), xp.INTERNALPLUGINSPATH, 'version.txt'))
        self.flID: Optional[XPLMFlightLoopID] = None
        self.current_version: Optional[Version] = None

    def XPluginStart(self: Self) -> tuple[str, str, str]:
        return 'FirstTime', 'xppython3.firstTime', 'Performs tasks which should be run "first time" for XPPython3 plugin'

    def XPluginEnable(self: Self) -> int:
        self.current_version = Version(xp.VERSION)
        try:
            touch_version = get_version(self.touch_file)
        except VersionUnknownException:
            touch_version = Version('0.0')

        # Check (and update if necessary) required modules
        requirements = ['numpy>=1.26.4', 'freetype-py>=2.4.0', 'pillow>=10.3.0', 'charset-normalizer>=3.4.1', 'cryptography>=46.0.3']
        if has_imgee_wheel():
            requirements.append(IMGEE)
        else:
            xp.log(f"{IMGEE} is not available for this platform: not installed (no xp_imgui windows)")
        xp_pip.load_requirements(requirements, force=False)

        if self.current_version > touch_version:
            self.flID = xp.createFlightLoop(self.flightLoopCallback)
            xp.log(f"Current is {self.current_version} and touchfile is {touch_version}")
            xp.scheduleFlightLoop(self.flID, -1)
            return 1

        return 0

    def flightLoopCallback(self: Self, _sinceLastCall: float, _sinceLastFlightLoop: float, _counter: float, _refcon: Any) -> int:
        # we do work within a flight loop so we can display progress / results
        # in a window. The flight loop callback is not enabled & nothing is done if the touch_file exists.

        self.firstTime()
        with open(self.touch_file, 'w', encoding="UTF-8") as fp:
            fp.write(f'{self.current_version}\n')
        # execute only once
        self.disablePlugin()
        return 0

    def XPluginDisable(self: Self) -> None:
        if self.flID:
            xp.destroyFlightLoop(self.flID)

    def firstTime(self: Self) -> None:
        # 1) Create PythonPlugins if not already exists
        pluginsPath = os.path.normpath(os.path.join(xp.getSystemPath(), xp.PLUGINSPATH))
        if not os.path.exists(pluginsPath):
            xp.log(f"Making directory for 3rd party python plugins: {pluginsPath}")
            os.makedirs(pluginsPath)

        # 2) Download current set of samples
        samples.download()

        # 3) Delete local XPPython3/imgui directory, if exists (was used in older releases)
        imgui_dir = os.path.normpath(os.path.join(xp.getSystemPath(), xp.INTERNALPLUGINSPATH, "imgui"))
        if os.path.exists(imgui_dir):
            xp.log("Found, and removing old XPPython3/imgui directory")
            shutil.rmtree(imgui_dir)

        # 4) add other modules
        requirements: List[str] = []
        xp_pip.load_requirements(requirements)

    def disablePlugin(self: Self) -> None:
        # Mark this python plugin disabled:
        # This will cause it to not be included in the XPPython3 performance window.
        # and this plugin will not be reloaded & will not receive XP messages
        #
        # Normally, you'd disable a plugin by returning '0' in XPluginEnable.
        # Here, we disable the plugin _after_ it's done it's stuff. "Disabled"
        # is kind of a misnomer therefore. By disabling it "late", we stop
        # it from receiving futher messages and prevent it from appearing in
        # the 'performance' popup window.
        xp.disablePythonPlugin('xppython3.firstTime')


def get_version(filename: str) -> Version:
    """
        return Version instance from contents of file (or Version(0.0))
    """
    try:
        with open(filename, "r", encoding="UTF-8") as fp:
            content = fp.read().replace('XPPython3', '')
            return Version(content)
    except (FileNotFoundError, PermissionError):
        return Version(None)
