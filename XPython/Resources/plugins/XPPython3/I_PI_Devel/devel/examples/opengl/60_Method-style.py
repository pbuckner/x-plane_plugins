# Method-style: enable / draw / disable written as they would be as methods of a plugin's class, so the code moves
# between the two almost unchanged. `self` is `STATE` (kept across applies): self.angle here is STATE.angle.
TITLE = "Method-style"
TRANSLATE = False          # draw() in X-Plane's coordinates (xp.getWindowGeometry), as a plugin's draw callback


def enable(self):
    self.default(angle=0.0, speed=90.0)


def draw(self, windowID, refCon):
    left, top, right, bottom = xp.getWindowGeometry(windowID)
    w, h = right - left, top - bottom
    xpgl.drawRectangle(left, bottom, w, h, color=(0.1, 0.1, 0.12))
    self.angle = (self.angle + self.speed / 60) % 360
    GL.glPushMatrix()
    GL.glTranslatef(left + w / 2, bottom + h / 2, 0)
    GL.glRotatef(self.angle, 0, 0, 1)
    xpgl.drawRectangle(-60, -60, 120, 120, color=Colors["orange"])
    GL.glPopMatrix()
    xpgl.drawText(self.font, left + 10, top - 24, f"self.angle = {self.angle:5.1f}    (window {windowID})", "L")


def disable(self):
    print(f"disable: angle {self.angle:.1f}")
