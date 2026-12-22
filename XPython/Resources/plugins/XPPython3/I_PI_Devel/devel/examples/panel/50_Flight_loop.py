# enable() / disable(): what the code registers with X-Plane -- here a flight loop -- is registered in enable() and
# unregistered in disable(), as a plugin does in XPluginEnable / XPluginDisable. Without disable(), every apply
# would add another flight loop, the old ones still calling the replaced code. (Apply a few times, or Reset state:
# still one loop. Without X-Plane -- standalone.py -- flight loops don't run: the count stays 0.)
TITLE = "Flight loop"
TRANSLATE = False          # draw() in X-Plane's coordinates (xp.getWindowGeometry), as a plugin's draw callback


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
    left, top, right, bottom = xp.getWindowGeometry(windowID)
    xp.polygon(xp.makeColor(0.1, 0.1, 0.12, 1.0), [(left, bottom), (left, top), (right, top), (right, bottom)])
    font, white, x = STATE.font, STATE.WHITE, left + 20
    xp.fontDrawString(font, white, 18, x, top - 40, f"flight loop calls: {STATE.calls}", xp.JustLeft)
    xp.fontDrawString(font, white, 13, x, top - 70, "enable() created it; disable() destroys it:", xp.JustLeft)
    xp.fontDrawString(font, white, 13, x, top - 90, "apply again, or Reset state -- still one loop.", xp.JustLeft)
