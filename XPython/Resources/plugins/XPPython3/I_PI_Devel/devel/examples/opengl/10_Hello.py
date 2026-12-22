# Edit this code, then press Ctrl+Enter (or Apply). With Auto-apply on, it re-runs as you type.
# draw(windowID, refCon) is the display window's draw function: it is called every frame (with the window's ID, and
# refCon -- STATE.refCon if you set it, else None -- as any X-Plane window draw callback is:
# the two parameters are required, even if unused),
# drawing with OpenGL (GL, xpgl).
# It draws in X-Plane's coordinates, as a plugin's draw callback does: the window is where xp.getWindowGeometry()
# says -- left, top, right, bottom -- y up.
TITLE = "Hello, OpenGL Canvas"
TRANSLATE = False          # draw() in X-Plane's coordinates (xp.getWindowGeometry), as a plugin's draw callback


def enable():
    STATE.default(speed=1.0)


def draw(windowID, refCon):
    left, top, right, bottom = xp.getWindowGeometry(windowID)
    w, h = right - left, top - bottom
    xpgl.drawRectangle(left, bottom, w, h, color=(0.08, 0.10, 0.14))      # the background
    xpgl.drawText(STATE.font, left + w / 2, top - 40, "Hello, OpenGL Canvas", "C")

    # a spinning bar: OpenGL's matrix stack -- push, translate / rotate, draw, pop
    cx, cy = left + w / 2, bottom + h / 2 - 20
    GL.glPushMatrix()
    GL.glTranslatef(cx, cy, 0)
    GL.glRotatef((time.time() * 90 * STATE.speed) % 360, 0, 0, 1)
    xpgl.drawRectangle(-80, -8, 160, 16, color=Colors["cyan"])
    GL.glPopMatrix()
    xpgl.drawCircle(cx, cy, 100, thickness=2, num_vertices=64, color=(0.7, 0.7, 0.7))
