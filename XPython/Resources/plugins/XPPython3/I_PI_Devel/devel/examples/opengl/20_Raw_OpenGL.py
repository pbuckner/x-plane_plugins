# Immediate-mode OpenGL: glBegin / glColor / glVertex / glEnd. Set the state with xp.setGraphicsState()
# (fog, texture units, lighting, alpha testing, alpha blending, depth testing, depth writing), as in plugins.
TITLE = "Raw OpenGL"
TRANSLATE = False          # draw() in X-Plane's coordinates (xp.getWindowGeometry), as a plugin's draw callback


def draw(windowID, refCon):
    left, top, right, bottom = xp.getWindowGeometry(windowID)
    w, h = right - left, top - bottom
    xp.setGraphicsState(0, 0, 0, 0, 1, 0, 0)          # no textures; alpha blending on
    GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)

    GL.glBegin(GL.GL_TRIANGLES)                        # a triangle, a color per corner
    GL.glColor4f(1, 0.3, 0.3, 1); GL.glVertex2f(left + w * 0.15, bottom + h * 0.2)
    GL.glColor4f(0.3, 1, 0.4, 1); GL.glVertex2f(left + w * 0.5, bottom + h * 0.85)
    GL.glColor4f(0.3, 0.5, 1, 1); GL.glVertex2f(left + w * 0.85, bottom + h * 0.2)
    GL.glEnd()

    GL.glLineWidth(3)                                  # a pulsing outline
    a = 0.5 + 0.5 * math.sin(time.time() * 3)
    GL.glColor4f(1, 1, 1, a)
    GL.glBegin(GL.GL_LINE_LOOP)
    for x, y in ((0.1, 0.1), (0.1, 0.9), (0.9, 0.9), (0.9, 0.1)):
        GL.glVertex2f(left + w * x, bottom + h * y)
    GL.glEnd()
    GL.glLineWidth(1)
