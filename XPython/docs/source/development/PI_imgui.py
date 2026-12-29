from typing import Self, Any, Optional
import os
from XPPython3 import xp
from XPPython3 import xp_imgui
from XPPython3.xp_typing import XPLMCommandRef

# THIS PLUGIN works with "old": pyimgui and "new" xppython3 imgui:
# Select one of the two following import lines
# vvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvv
# import imgui
from imgui_bundle import imgui
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^


# Simple imgui demo
# 1) Create command and attach it to 'IMGUI Window" menu item
# 2) On menu item selection, create new IMGUI window with a few standard imgui widgets
#    imgui code is executed during new window's draw() callback.
# We don't actually do much with the window's data other than
# store it (per-window) in a data-structure associated with the window's
# reference constant. Presumably, you'd be working with datarefs or other
# storage in a "real" plugin.

class PythonInterface:
    def __init__(self: Self) -> None:
        self.windowNumber = 0  # Number we increment, just to "know" which window I've just created
        self.imgui_windows: dict = {}  # {'xp_imgui.Window' instances}
        self.cmd: Optional[XPLMCommandRef] = None
        self.cmdRef = None

    def XPluginStart(self: Self) -> tuple[str, str, str]:
        # Create command and attach to Menu, to create a new IMGUI window
        self.cmd = xp.createCommand(f"xpppython3/{os.path.basename(__file__)}/createWindow",
                                    "Create IMGUI window")
        xp.registerCommandHandler(self.cmd, self.commandHandler, 1, self.cmdRef)
        xp.appendMenuItemWithCommand(xp.findPluginsMenu(), 'IMGUI Window', self.cmd)

        return 'PI_imgui v1.1', 'xppython3.imgui_test', 'Simple IMGUI test plugin'

    def XPluginEnable(self: Self) -> int:
        return 1

    def XPluginStop(self: Self) -> None:
        # unregister command and clean up menu
        xp.unregisterCommandHandler(self.cmd, self.commandHandler, 1, self.cmdRef)
        xp.clearAllMenuItems(xp.findPluginsMenu())

    def XPluginDisable(self: Self) -> None:
        # delete any imgui_windows, clear the structure
        for x in list(self.imgui_windows):
            self.imgui_windows[x]['instance'].delete()
            del self.imgui_windows[x]

    def commandHandler(self: Self, _cmdRef: XPLMCommandRef, phase: int, _refCon: Any):
        if phase == xp.CommandBegin:
            # For fun, we'll create a NEW window each time the command is invoked.
            version = "Old ImGui" if imgui.__name__ == "imgui" else "New XPPython3 ImGui"
            self.createWindow(f'{os.path.basename(__file__)} Window #{self.windowNumber} using {version}')
            self.windowNumber += 1
        return 1

    def createWindow(self, title):
        # Update my imgui_windows dict with information about the new window, including (for
        # demo purposes) stored values of the various widgets.
        #
        # The only thing we really need is a unique reference constant, which
        # we pass into as part of initialization of the xp_imgui.Window() class
        #
        # In this example, we'll use this local data as the reference constant.
        self.imgui_windows[title] = {'instance': None,
                                     'title': title,
                                     'numButtonPressed': 0,
                                     'checkbox1': False,
                                     'checkbox2': True,
                                     'radio': 1,
                                     'slider': 4.75,
                                     'text': 'type here'}

        l, t, _r, _b = xp.getScreenBoundsGlobal()
        width = 600
        height = 600
        left_offset = 110
        top_offset = 110

        # Create the imgui Window, and save it.
        self.imgui_windows[title].update({
            'instance': xp_imgui.Window(left=l + left_offset,
                                        top=t - top_offset,
                                        right=l + left_offset + width,
                                        bottom=t - (top_offset + height),
                                        visible=1,
                                        draw=self.drawWindow,
                                        refCon=self.imgui_windows[title],
                                        binding=imgui)})

        # and (optionally) set the title of the created window using .setTitle()
        self.imgui_windows[title]['instance'].setTitle(title)
        return

    def drawWindow(self, _windowID, refCon):
        # LABEL
        imgui.text("Simple Label")

        # COLORED LABEL
        if imgui.__name__ == 'imgui':  # "old" pyimgui
            imgui.text_colored(text="Colored Label", r=1.0, g=0.0, b=0.0, a=1.0)
        else:  # "new" xppython3 imgui
            imgui.text_colored(imgui.ImVec4(1, 0, 0, 1), "Colored Label")

        # BUTTON
        if imgui.button(f"Button Pressed #{refCon['numButtonPressed']} times"):
            # every time it's pressed, we increment it's label.
            refCon['numButtonPressed'] += 1

        # TEXT INPUT
        _changed, refCon['text'] = imgui.input_text("Text Input", refCon['text'])

        # CHECKBOX
        _changed, refCon['checkbox1'] = imgui.checkbox("Check 1",
                                                       refCon['checkbox1'])
        _changed, refCon['checkbox2'] = imgui.checkbox("Check 2",
                                                       refCon['checkbox2'])
            

        # RADIO
        if imgui.radio_button("A", refCon['radio'] == 0):
            refCon['radio'] = 0
        imgui.same_line()
        if imgui.radio_button("B", refCon['radio'] == 1):
            refCon['radio'] = 1
        imgui.same_line()
        if imgui.radio_button("C", refCon['radio'] == 2):
            refCon['radio'] = 2

        # SLIDER
        _changed, refCon['slider'] = imgui.slider_float("Slider", refCon['slider'], 0.0, 10.0)
        return
