
# ImGee: knobs, toggles and Markdown (imgee, imgee.markdown).
TITLE = "ImGee widgets"


def enable():
    STATE.default(volume=0.6, heading=180.0, lights=False)


def draw(windowID, refCon):
    markdown.text_wrapped("**ImGee** widgets. *Double-click* a knob to reset it; the wheel turns it too.")
    _, STATE.volume = imgee.knob_percent("Volume", STATE.volume, v_default=0.6)
    imgui.same_line()
    _, STATE.heading = imgee.knob("HDG", STATE.heading, 0.0, 359.0, 180.0, "%.0f")
    _, STATE.lights = imgee.toggle_button("Landing lights", STATE.lights)
    timed_tooltip.text("Toggle with a click or the mouse wheel")
    markdown.text(f"<badge>{'ON' if STATE.lights else 'OFF'}</badge> volume **{STATE.volume:.0%}**, "
                  f"heading `{STATE.heading:03.0f}`")
