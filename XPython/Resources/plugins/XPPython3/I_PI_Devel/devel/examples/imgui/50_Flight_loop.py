# enable() / disable(): what the code registers with X-Plane -- here a flight loop -- is registered in enable() and
# unregistered in disable(), as a plugin does in XPluginEnable / XPluginDisable. Without disable(), every apply
# would add another flight loop, the old ones still calling the replaced code. (Apply a few times, or Reset state:
# still one loop. Without X-Plane -- standalone.py -- flight loops don't run: the count stays 0.)
TITLE = "Flight loop"


def enable():
    STATE.calls = 0
    STATE.loop = xp.createFlightLoop(count)
    xp.scheduleFlightLoop(STATE.loop, -1)            # call it next frame


def count(since, elapsed, counter, refCon):
    STATE.calls += 1
    return -1                                        # ... and the frame after that


def disable():
    if STATE.loop is not None:
        xp.destroyFlightLoop(STATE.loop)
    STATE.loop = None


def draw(windowID, refCon):
    imgui.text(f"flight loop calls: {STATE.calls}")
    imgui.text_wrapped("enable() created it; disable() destroys it: apply again, or Reset state -- still one loop.")
