# Method-style: enable / draw / disable written as they would be as methods of a plugin's class, so the code moves
# between the two almost unchanged. `self` is `STATE` (kept across applies): self.clicks here is STATE.clicks.
TITLE = "Method-style"


def enable(self):
    self.default(clicks=0, speed=1.0)


def draw(self, windowID, refCon):
    imgui.text(f"window {windowID}, refCon {refCon!r}")
    if imgui.button(f"Clicked {self.clicks} times"):
        self.clicks += 1
    _, self.speed = imgui.slider_float("speed", self.speed, 0.0, 5.0)
    imgui.progress_bar(0.5 + 0.5 * math.sin(time.time() * self.speed), V2(-1, 0))


def disable(self):
    print(f"disable: clicked {self.clicks} times")
