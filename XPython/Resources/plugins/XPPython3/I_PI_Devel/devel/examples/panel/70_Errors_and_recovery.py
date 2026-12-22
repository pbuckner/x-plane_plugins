# What happens on errors:
#  - a syntax error, or an exception while the module runs: the last good code keeps running
#  - an exception in draw(): draw() pauses, the display shows the traceback (Apply, or Reset state, retries)
#  - a push without its pop (transformPush, scissorPush ...): popped after each draw(), with a warning
TITLE = "Errors and recovery"
TRANSLATE = False          # draw() in X-Plane's coordinates (xp.getWindowGeometry), as a plugin's draw callback


def draw(windowID, refCon):
    left, top, right, bottom = xp.getWindowGeometry(windowID)
    xp.polygon(xp.makeColor(0.1, 0.1, 0.12, 1.0), [(left, bottom), (left, top), (right, top), (right, bottom)])
    xp.transformPush()                       # never popped: recovered after draw() (see the output pane)
    xp.transformTranslate(left + 20, top - 40)
    font, white = STATE.font, STATE.WHITE
    xp.fontDrawString(font, white, 14, 0, 0, "This transformPush() is never popped: it is recovered.", xp.JustLeft)
    xp.fontDrawString(font, white, 14, 0, -24, "Uncomment the raise below, and apply.", xp.JustLeft)
    # raise ValueError("raised on purpose -- fix it, then apply")
