# A gauge with xpgl: arcs, lines and text; a dataref found once in enable(), read every frame in draw().
TITLE = "Airspeed"
TRANSLATE = False          # draw() in X-Plane's coordinates (xp.getWindowGeometry), as a plugin's draw callback

LO, HI = 0, 200                  # knots
START, SWEEP = 225, 270          # degrees (clockwise from 12 o'clock): where LO is, and how far to HI


def enable():
    STATE.ref = xp.findDataRef("sim/flightmodel/position/indicated_airspeed")


def draw(windowID, refCon):
    left, top, right, bottom = xp.getWindowGeometry(windowID)
    w, h = right - left, top - bottom
    cx, cy, r = left + w / 2, bottom + h / 2, min(w, h) / 2 - 20
    xpgl.drawRectangle(left, bottom, w, h, color=Colors["black"])
    # the green arc, 60-140 kt (xpgl's angles: degrees counterclockwise from 3 o'clock)
    xpgl.drawArc(cx, cy, r - 6, r, xpgl_angle(140), angle(140) - angle(60), color=(0.2, 0.8, 0.3))
    ias = (xp.getDataf(STATE.ref) or 0.0) if STATE.ref else 0.0
    ias = ias or (100 + 80 * math.sin(time.time() / 2))          # (no sim data: something to look at)
    for kt in range(LO, HI + 1, 10):                             # ticks; numbers every 20 kt
        long = kt % 20 == 0
        x1, y1 = point(cx, cy, r, angle(kt))
        x2, y2 = point(cx, cy, r - (16 if long else 8), angle(kt))
        xpgl.drawLine(x1, y1, x2, y2, thickness=2 if long else 1)
        if long:
            x, y = point(cx, cy, r - 32, angle(kt))
            xpgl.drawText(STATE.font, x, y - 5, str(kt), "C")
    GL.glPushMatrix()                                            # the needle (pointing up), rotated
    GL.glTranslatef(cx, cy, 0)
    GL.glRotatef(-angle(min(max(ias, LO), HI)), 0, 0, 1)         # (glRotatef: positive is counterclockwise)
    xpgl.drawTriangle(-4, 0, 0, r - 12, 4, 0, color=(1.0, 0.6, 0.1))
    GL.glPopMatrix()
    xpgl.drawText(STATE.font, cx, cy - r / 2, f"{ias:3.0f} KT", "C")


def angle(kt):                                   # clockwise from 12 o'clock
    return START + SWEEP * (kt - LO) / (HI - LO)


def xpgl_angle(kt):                              # counterclockwise from 3 o'clock, 0 to 360 (drawArc's start
    return (90 - angle(kt)) % 360                #  must not be negative: it wraps only that one)


def point(cx, cy, r, a):
    rad = math.radians(a)
    return cx + r * math.sin(rad), cy + r * math.cos(rad)
