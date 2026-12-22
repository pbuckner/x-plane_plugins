# Datarefs: found once in enable(), read every frame in draw().
TITLE = "Flight data"

GAUGES = [  # label, dataref, min, max
    ("IAS (kt)", "sim/flightmodel/position/indicated_airspeed", 0, 250),
    ("Altitude (ft)", "sim/cockpit2/gauges/indicators/altitude_ft_pilot", 0, 20000),
    ("Vert speed (fpm)", "sim/cockpit2/gauges/indicators/vvi_fpm_pilot", -2000, 2000),
    ("Heading (deg)", "sim/cockpit2/gauges/indicators/heading_electric_deg_mag_pilot", 0, 360),
]


def enable():
    STATE.refs = {label: xp.findDataRef(path) for label, path, _, _ in GAUGES}


def value(label):
    ref = STATE.refs.get(label)
    return (xp.getDataf(ref) or 0.0) if ref else 0.0


def draw(windowID, refCon):
    for label, _, lo, hi in GAUGES:
        v = value(label)
        frac = min(max((v - lo) / (hi - lo), 0.0), 1.0)
        imgui.text(label)
        imgui.same_line(150)
        imgui.progress_bar(frac, V2(-1, 0), f"{v:,.0f}")
    compass(value("Heading (deg)"))


def compass(heading, radius=70):
    dl = imgui.get_window_draw_list()
    p = imgui.get_cursor_screen_pos()
    c = V2(p.x + radius + 10, p.y + radius + 10)
    white = imgui.get_color_u32(V4(1, 1, 1, 1))
    dl.add_circle(c, radius, white, 64, 2.0)
    for i, name in enumerate("NESW"):
        a = math.radians(i * 90 - heading)
        dl.add_text(V2(c.x + math.sin(a) * (radius - 14) - 4, c.y - math.cos(a) * (radius - 14) - 7), white, name)
    dl.add_line(V2(c.x, c.y - radius + 2), V2(c.x, c.y - radius + 20), imgui.get_color_u32(V4(1, 0.5, 0, 1)), 3.0)
    imgui.dummy(V2(2 * radius + 20, 2 * radius + 20))
