# Method-style: enable / draw / disable written as they would be as methods of a plugin's class, so the code moves
# between the two almost unchanged. `self` is `STATE` (kept across applies): self.angle here is STATE.angle.
TITLE = "Method-style"
TRANSLATE = False          # draw() in X-Plane's coordinates (xp.getWindowGeometry), as a plugin's draw callback


def enable(self):
    self.default(angle=0.0, speed=90.0)


def draw(self, windowID, refCon):
    left, top, right, bottom = xp.getWindowGeometry(windowID)
    cx, cy = (left + right) / 2, (bottom + top) / 2
    xp.polygon(xp.makeColor(0.1, 0.1, 0.12, 1.0), [(left, bottom), (left, top), (right, top), (right, bottom)])
    self.angle = (self.angle + self.speed / 60) % 360
    xp.transformPush()
    xp.transformRotate(cx, cy, self.angle)
    xp.polygon(xp.makeColor(1.0, 0.6, 0.2, 1.0),
               [(cx - 60, cy - 60), (cx - 60, cy + 60), (cx + 60, cy + 60), (cx + 60, cy - 60)])
    xp.transformPop()
    xp.fontDrawString(self.font, self.WHITE, 14, left + 10, top - 24,
                      f"self.angle = {self.angle:5.1f}    (window {windowID})", xp.JustLeft)


def disable(self):
    print(f"disable: angle {self.angle:.1f}")
