# Transforms (translate, rotate, scale: until the pop) and the scissor (drawing only inside a rectangle).
TITLE = "Transforms & scissor"
TRANSLATE = False          # draw() in X-Plane's coordinates (xp.getWindowGeometry), as a plugin's draw callback


def draw(windowID, refCon):
    left, top, right, bottom = xp.getWindowGeometry(windowID)
    w, h = right - left, top - bottom
    xp.polygon(xp.makeColor(0.1, 0.1, 0.12, 1.0), [(left, bottom), (left, top), (right, top), (right, bottom)])
    t = time.time()
    for i in range(6):                                  # the same square, translated / rotated / scaled
        xp.transformPush()
        xp.transformTranslate(left + 40 + i * (w - 80) / 5, bottom + h * 0.7)
        xp.transformRotate(0, 0, (t * 60 + i * 30) % 360)
        xp.transformScale(0.5 + i * 0.15, 0.5 + i * 0.15)
        xp.polygon(xp.makeColor(0.2 + i * 0.15, 0.5, 1 - i * 0.12, 1.0),
                   [(-20, -20), (-20, 20), (20, 20), (20, -20)])
        xp.transformPop()

    # the scissor: a big disc, drawn only inside a moving rectangle (outlined)
    sx = left + w / 2 + (w / 3) * math.sin(t)
    box = (int(sx - 70), int(bottom + h * 0.45), int(sx + 70), int(bottom + h * 0.05))   # left, top, right, bottom
    xp.scissorPush()
    xp.scissorSet(*box)
    xp.polygon(xp.makeColor(1, 0.6, 0.2, 1.0),
               [(left + w / 2 + 120 * math.cos(a / 20), bottom + h * 0.25 + 120 * math.sin(a / 20))
                for a in range(126)])
    xp.scissorPop()
    xp.lineLoop(STATE.WHITE, [(box[0], box[3]), (box[0], box[1]), (box[2], box[1]), (box[2], box[3])])
