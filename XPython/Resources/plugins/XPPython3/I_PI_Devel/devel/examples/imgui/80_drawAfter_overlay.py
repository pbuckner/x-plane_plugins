# drawAfter(windowID, refCon): called each frame after ImGui has drawn the window -- as an xp_imgui.Window's
# drawAfter -- so what it draws with panel graphics (the display window's content type) is on top of the ImGui
# widgets. Panel graphics drawn in draw() runs before ImGui, and the window's background covers it.
# drawAfter() works as Panel Canvas's draw(): refCon as draw()'s, and with TRANSLATE (the default) (0, 0) is the
# window's bottom-left corner, y up. ImGui calls there raise: ImGui's frame is over by then.
TITLE = "drawAfter overlay"


def enable():
    STATE.default(angle=45.0, spin=False)


def draw(windowID, refCon):
    _, STATE.angle = imgui.slider_float("angle", STATE.angle, 0.0, 360.0, "%.0f deg")
    _, STATE.spin = imgui.checkbox("spin", STATE.spin)
    if STATE.spin:
        STATE.angle = (STATE.angle + 1.0) % 360.0
    imgui.text_wrapped("The dial and its needle are drawn by drawAfter(), with panel graphics, over this "
                       "ImGui window.")


def drawAfter(windowID, refCon):
    left, top, right, bottom = xp.getWindowGeometry(windowID)
    w, h = right - left, top - bottom
    cx, cy, r = w / 2, (h - 90) / 2, min(w, h - 90) / 2 - 20     # below the widgets
    ring = [(cx + r * math.cos(2 * math.pi * i / 64), cy + r * math.sin(2 * math.pi * i / 64)) for i in range(64)]
    xp.lineLoopWithWidth(xp.makeColor(1.0, 1.0, 1.0, 0.7), 2.0, ring)
    for i in range(12):                                          # ticks every 30 degrees
        a = math.radians(i * 30)
        xp.linesWithWidth(xp.makeColor(1.0, 1.0, 1.0, 0.7), 2.0,
                          [(cx + r * math.sin(a), cy + r * math.cos(a)),
                           (cx + (r - 12) * math.sin(a), cy + (r - 12) * math.cos(a))])
    a = math.radians(STATE.angle)                                # the needle: clockwise from 12 o'clock
    xp.setLineCap(xp.LineCapRound)
    xp.linesWithWidth(xp.makeColor(1.0, 0.6, 0.1, 1.0), 6.0,
                      [(cx, cy), (cx + (r - 18) * math.sin(a), cy + (r - 18) * math.cos(a))])
    xp.setLineCap()
