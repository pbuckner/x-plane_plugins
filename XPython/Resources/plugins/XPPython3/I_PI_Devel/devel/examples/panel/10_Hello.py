# Edit this code, then press Ctrl+Enter (or Apply). With Auto-apply on, it re-runs as you type.
# draw(windowID, refCon) is the display window's draw function: it is called every frame (with the window's ID, and
# refCon -- STATE.refCon if you set it, else None -- as any X-Plane window draw callback is:
# the two parameters are required, even if unused),
# drawing with X-Plane's panel graphics.
# It draws in X-Plane's coordinates, as a plugin's draw callback does: the window is where xp.getWindowGeometry()
# says -- left, top, right, bottom -- y up.
TITLE = "Hello, Panel Canvas"
TRANSLATE = False          # draw() in X-Plane's coordinates (xp.getWindowGeometry), as a plugin's draw callback


def enable():
    STATE.default(speed=1.0)


def draw(windowID, refCon):
    left, top, right, bottom = xp.getWindowGeometry(windowID)
    w, h = right - left, top - bottom
    xp.polygon(xp.makeColor(0.08, 0.10, 0.14, 1.0), [(left, bottom), (left, top), (right, top), (right, bottom)])
    xp.fontDrawString(STATE.font, STATE.WHITE, 24, left + w / 2, top - 40, "Hello, Panel Canvas", xp.JustCenter)

    # a spinning bar: transforms rotate everything drawn after them, until the pop
    cx, cy = left + w / 2, bottom + h / 2 - 20
    xp.transformPush()
    xp.transformRotate(cx, cy, (time.time() * 90 * STATE.speed) % 360)
    xp.polygon(xp.makeColor(0.3, 0.7, 1.0, 1.0),
               [(cx - 80, cy - 8), (cx - 80, cy + 8), (cx + 80, cy + 8), (cx + 80, cy - 8)])
    xp.transformPop()
    circle(cx, cy, 100, xp.makeColor(1, 1, 1, 0.5))


def circle(x, y, r, c, n=64):
    xp.lineLoopWithWidth(c, 2.0, [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n))
                                  for i in range(n)])
