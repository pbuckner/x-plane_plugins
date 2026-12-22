# A gauge: a dataref, found once in enable(), read every frame in draw().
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
    xp.polygon(STATE.BLACK, [(left, bottom), (left, top), (right, top), (right, bottom)])
    ias = (xp.getDataf(STATE.ref) or 0.0) if STATE.ref else 0.0
    ias = ias or (100 + 80 * math.sin(time.time() / 2))          # (no sim data: something to look at)
    for kt in range(LO, HI + 1, 10):                             # ticks; numbers every 20 kt
        a = angle(kt)
        long = kt % 20 == 0
        inner = r - (16 if long else 8)
        xp.linesWithWidth(STATE.WHITE, 2.0 if long else 1.0, [point(cx, cy, r, a), point(cx, cy, inner, a)])
        if long:
            x, y = point(cx, cy, r - 32, a)
            xp.fontDrawString(STATE.font, STATE.WHITE, 13, x, y - 5, str(kt), xp.JustCenter)
    xp.transformPush()                                           # the needle: one polygon (pointing up), rotated
    xp.transformRotate(cx, cy, -angle(min(max(ias, LO), HI)))   # (transformRotate: positive is counterclockwise)
    xp.polygon(xp.makeColor(1.0, 0.6, 0.1, 1.0), [(cx - 4, cy), (cx, cy + r - 12), (cx + 4, cy)])
    xp.transformPop()
    xp.fontDrawString(STATE.font, STATE.WHITE, 18, cx, cy - r / 2, f"{ias:3.0f} KT", xp.JustCenter)


def angle(kt):
    return START + SWEEP * (kt - LO) / (HI - LO)


def point(cx, cy, r, a):                          # a: degrees clockwise from 12 o'clock
    rad = math.radians(a)
    return cx + r * math.sin(rad), cy + r * math.cos(rad)
