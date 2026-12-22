# The drawing primitives: one color, or a color per vertex (the ...c calls: (x, y, color) vertices).
TITLE = "Primitives"
TRANSLATE = False          # draw() in X-Plane's coordinates (xp.getWindowGeometry), as a plugin's draw callback


def draw(windowID, refCon):
    left, top, right, bottom = xp.getWindowGeometry(windowID)
    w, h = right - left, top - bottom
    xp.polygon(xp.makeColor(0.12, 0.12, 0.14, 1.0), [(left, bottom), (left, top), (right, top), (right, bottom)])
    red, green = xp.makeColor(1, 0.3, 0.3, 1.0), xp.makeColor(0.3, 1, 0.4, 1.0)
    blue, yellow = xp.makeColor(0.3, 0.5, 1, 1.0), xp.makeColor(1, 0.9, 0.2, 1.0)
    cell(left, bottom, w, h, 0, 0, "lines", lambda x, y, s: xp.lines(
        red, [(x, y), (x + s, y + s), (x, y + s), (x + s, y)]))
    cell(left, bottom, w, h, 1, 0, "lineStripWithWidth", lambda x, y, s: xp.lineStripWithWidth(
        green, 3.0, [(x, y), (x + s / 3, y + s), (x + 2 * s / 3, y), (x + s, y + s)]))
    cell(left, bottom, w, h, 2, 0, "lineLoopStipple", lambda x, y, s: xp.lineLoopStipple(
        yellow, [(x, y), (x, y + s), (x + s, y + s), (x + s, y)], 6.0, 2.0))
    cell(left, bottom, w, h, 0, 1, "polygon", lambda x, y, s: xp.polygon(
        blue, [(x, y), (x + s / 2, y + s), (x + s, y)]))
    cell(left, bottom, w, h, 1, 1, "polygonc", lambda x, y, s: xp.polygonc(
        [(x, y, red), (x + s / 2, y + s, green), (x + s, y, blue)]))
    cell(left, bottom, w, h, 2, 1, "quadstripc", lambda x, y, s: xp.quadstripc(
        [(x, y, red), (x, y + s, red), (x + s / 2, y, green), (x + s / 2, y + s, green),
         (x + s, y, blue), (x + s, y + s, blue)]))


def cell(left, bottom, w, h, col, row, label, fn, n=3):
    cw, ch = w / n, (h - 10) / 2
    x, y = left + col * cw, bottom + h - (row + 1) * ch
    pad = 24
    fn(x + pad, y + pad, min(cw, ch) - 2 * pad - 10)
    xp.fontDrawString(STATE.font, STATE.WHITE, 12, x + 8, y + ch - 16, label, xp.JustLeft)
