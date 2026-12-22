# The window's draw list: shapes animated with time.time().
TITLE = "Drawing"


def enable():
    STATE.default(count=12, size=10.0, color=[0.3, 0.7, 1.0])


def draw(windowID, refCon):
    _, STATE.count = imgui.slider_int("dots", STATE.count, 1, 60)
    _, STATE.size = imgui.slider_float("size", STATE.size, 2.0, 30.0)
    _, STATE.color = imgui.color_edit3("color", STATE.color)
    avail = imgui.get_content_region_avail()
    p = imgui.get_cursor_screen_pos()
    w, h = max(avail.x, 50), max(avail.y, 50)
    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(p, V2(p.x + w, p.y + h), imgui.get_color_u32(V4(0.08, 0.08, 0.1, 1)), 6.0)
    t = time.time()
    r, g, b = STATE.color
    for i in range(STATE.count):
        a = t + i * 2 * math.pi / STATE.count
        x = p.x + w / 2 + math.cos(a) * w * 0.35
        y = p.y + h / 2 + math.sin(2 * a) * h * 0.3
        fade = 0.4 + 0.6 * i / STATE.count
        dl.add_circle_filled(V2(x, y), STATE.size, imgui.get_color_u32(V4(r * fade, g * fade, b * fade, 1)))
    imgui.dummy(V2(w, h))
