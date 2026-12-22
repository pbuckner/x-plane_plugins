# What happens on errors:
#  - a syntax error, or an exception while the module runs: the last good code keeps running
#  - an exception in draw(): draw() pauses, the display shows the traceback (Apply, or Reset state, retries)
#  - a push without its pop (glPushMatrix, glPushAttrib ...): popped after each draw(), with a warning
TITLE = "Errors and recovery"
TRANSLATE = False          # draw() in X-Plane's coordinates (xp.getWindowGeometry), as a plugin's draw callback


def draw(windowID, refCon):
    left, top, right, bottom = xp.getWindowGeometry(windowID)
    w, h = right - left, top - bottom
    xpgl.drawRectangle(left, bottom, w, h, color=(0.1, 0.1, 0.12))
    GL.glPushMatrix()                        # never popped: recovered after draw() (see the output pane)
    GL.glTranslatef(left + 20, top - 40, 0)
    xpgl.drawText(STATE.font, 0, 0, "This glPushMatrix() is never popped: it is recovered.", "L")
    xpgl.drawText(STATE.font, 0, -24, "Uncomment the raise below, and apply.", "L")
    # raise ValueError("raised on purpose -- fix it, then apply")
