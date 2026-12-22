# xpgl images and masks: a texture, loaded once in enable(); a stencil mask clips what is drawn under it.
TITLE = "Image & mask"
TRANSLATE = False          # draw() in X-Plane's coordinates (xp.getWindowGeometry), as a plugin's draw callback

LOGO = os.path.join(xp.getSystemPath(), "Resources", "plugins", "XPPython3", "xppython3.png")


def enable():
    STATE.logo = xpgl.loadImage(LOGO) if os.path.exists(LOGO) else None


def draw(windowID, refCon):
    left, top, right, bottom = xp.getWindowGeometry(windowID)
    w, h = right - left, top - bottom
    xpgl.drawRectangle(left, bottom, w, h, color=(0.1, 0.1, 0.12))
    t = time.time()
    with xpgl.maskContext():                      # the mask: a triangle ...
        xpgl.drawTriangle(left + w / 2, top - 30, right - 40, bottom + 40, left + 40, bottom + 40)
        xpgl.drawUnderMask(stencil=True)          # ... and only inside it: a moving disc
        xpgl.drawCircle(left + w / 2 + 120 * math.sin(t), bottom + h / 2, 110, isFilled=True, color=Colors["orange"])
    if STATE.logo is not None:                    # the image, bouncing along the bottom
        x = left + (w - 120) * (0.5 + 0.5 * math.sin(t * 0.7))
        xpgl.drawTexture(STATE.logo, x, bottom + 10, 120, 120)
    xpgl.drawText(STATE.font, left + 10, top - 20, "xpgl.maskContext() / drawUnderMask()", "L")
