# What happens on errors:
#  - a syntax error, or an exception while the module runs: the last good code keeps running
#  - an exception in draw(): draw() pauses, the display shows the traceback and a Retry button
#  - an unbalanced push/pop or begin/end: ImGui's stacks are recovered after each draw()
TITLE = "Errors and recovery"


def draw(windowID, refCon):
    imgui.push_style_color(imgui.Col_.text, imgui.get_color_u32(V4(1, 0.5, 0.5, 1)))
    imgui.text("This push_style_color() is never popped: it is recovered after draw().")
    imgui.begin_group()
    imgui.text("Nor is this begin_group() ended.")
    if imgui.button("Raise an exception"):
        raise ValueError("raised on purpose -- fix it, or press Retry")
