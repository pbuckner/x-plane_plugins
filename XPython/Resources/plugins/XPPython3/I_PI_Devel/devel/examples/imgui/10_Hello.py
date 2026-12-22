# Edit this code, then press Ctrl+Enter (or Apply). With Auto-apply on, it re-runs as you type.
# draw(windowID, refCon) is the display window's draw function: it is called every frame (with the window's ID,
# and refCon -- STATE.refCon if you set it, else None -- as any xp_imgui.Window draw callback is:
# the two parameters are required, even if unused).
# `STATE` is kept across applies; enable() runs after each successful apply (as a plugin's XPluginEnable).
TITLE = "Hello, ImGui Canvas"


def enable():
    STATE.default(clicks=0, speed=1.0, name="pilot")


def draw(windowID, refCon):
    imgui.text(f"Hello, {STATE.name}!")
    _, STATE.name = imgui.input_text("name", STATE.name)
    if imgui.button(f"Clicked {STATE.clicks} times"):
        STATE.clicks += 1
        print("click", STATE.clicks)
    _, STATE.speed = imgui.slider_float("speed", STATE.speed, 0.0, 5.0)
    s = math.sin(time.time() * STATE.speed)
    imgui.progress_bar(0.5 + 0.5 * s, V2(-1, 0), f"{s:+.2f}")
