"""The look of XPPython3's own windows: xp_imgui windows (pyimgui), a light band with the logo and the window's
title at the top, a dark panel below it, both drawn with OpenGL. See About and Preferences -- and Performance, a small
window which has only the panel (BAND = False).

Everything used here comes with XPPython3 or X-Plane: a window may be opened before XPPython3 has downloaded its
other packages (imgui-bundle, imgee, Pillow ...).
"""
import os
import struct
import time
import zlib
from typing import Self, Any, Optional
from XPPython3 import xp

# imgui, OpenGL and xp_imgui are imported when a window is first opened: I_PI_Updater imports these modules, and
# must be able to update XPPython3 even if one of them is broken.

HEADER = 104                                             # the light band at the top, with the logo
MARGIN = 20
TITLE_SIZE = 32

LOGO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'xppython3.png')

HEADER_LEFT, HEADER_RIGHT = (1.0, 1.0, 1.0), (0.72, 0.84, 0.94)
BODY_TOP, BODY_BOTTOM = (0.13, 0.19, 0.27), (0.07, 0.10, 0.15)
YELLOW = (1.0, 0.83, 0.23)                               # (the logo's)
NAVY = (0.10, 0.20, 0.32, 1.0)
WHITE = (0.92, 0.94, 0.97, 1.0)
RED = (1.0, 0.50, 0.45, 1.0)
GREEN, AMBER, GRAY = (0.45, 0.85, 0.50, 1.0), (1.0, 0.80, 0.30, 1.0), (0.65, 0.70, 0.76, 1.0)


def font(name: str) -> str:
    """X-Plane's own copy of a font."""
    return os.path.join(xp.getSystemPath(), 'Resources', 'fonts', name)


def read_png(path: str) -> tuple[int, int, bytes]:
    """(width, height, RGBA rows, top first) of an 8-bit RGBA PNG, not interlaced: Pillow may not be installed."""
    with open(path, 'rb') as f:
        data = f.read()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError(f"{path} is not a PNG")
    width = height = 0
    compressed = b''
    pos = 8
    while pos < len(data):
        length, kind = struct.unpack('>I4s', data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + length]
        pos += length + 12
        if kind == b'IHDR':
            width, height, depth, color, _compression, _filter, interlace = struct.unpack('>IIBBBBB', chunk)
            if (depth, color, interlace) != (8, 6, 0):
                raise ValueError(f"{path} is not an 8-bit RGBA PNG without interlacing")
        elif kind == b'IDAT':
            compressed += chunk
    raw = zlib.decompress(compressed)
    stride = width * 4
    previous = bytearray(stride)
    rows = bytearray()
    for y in range(height):
        start = y * (stride + 1)
        how, row = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        for i in range(stride):
            left = row[i - 4] if i >= 4 else 0
            up = previous[i]
            if how == 1:
                row[i] = (row[i] + left) & 0xff
            elif how == 2:
                row[i] = (row[i] + up) & 0xff
            elif how == 3:
                row[i] = (row[i] + (left + up) // 2) & 0xff
            elif how == 4:
                corner = previous[i - 4] if i >= 4 else 0
                p = left + up - corner
                a, b, c = abs(p - left), abs(p - up), abs(p - corner)
                row[i] = (row[i] + (left if a <= b and a <= c else up if b <= c else corner)) & 0xff
        rows += row
        previous = row
    return width, height, bytes(rows)


class StyledWindow:
    """A window which draws itself: a subclass gives its names and size, and content()."""
    TITLE = "XPPython3"                                  # the window's title bar
    HEADING = "XPPython3"                                # on the band: large ...
    SUBHEADING = ""                                      # ... and below it
    BAND = True                                          # False: no band (nor logo, HEADING, SUBHEADING)
    FONT_SIZE = 16
    WIDTH, HEIGHT = 600, 316

    def __init__(self: Self) -> None:
        self._win: Any = None                            # the xp_imgui.Window, once opened
        self.title_font: Any = None
        self.logo: Optional[tuple[int, int, int]] = None  # (texture, width, height)
        self.logo_failed = False

    def createWindow(self: Self) -> None:
        from XPPython3 import xp_imgui                   # pylint: disable=import-outside-toplevel
        left, bottom = 100, 130
        win = xp_imgui.Window(left, bottom + self.HEIGHT, left + self.WIDTH, bottom, visible=1, draw=self.draw,
                              contentType=xp.WindowContentTypeOpenGL, binding='pyimgui',
                              defaultFontPath=font('Roboto-Regular.ttf'), defaultFontSize=self.FONT_SIZE)
        win.setTitle(self.TITLE)
        xp.setWindowResizingLimits(win.windowID, self.WIDTH, self.HEIGHT, self.WIDTH, self.HEIGHT)
        self.win = win

    @staticmethod
    def monitor() -> tuple[int, int, int, int]:
        """The main monitor's bounds (left, top, right, bottom)."""
        monitors: dict[int, tuple[int, int, int, int]] = {}

        def bounds(index: int, left: int, top: int, right: int, bottom: int, _refCon: Any) -> None:
            monitors[index] = (left, top, right, bottom)
        xp.getAllMonitorBoundsGlobal(bounds, None)       # (none, if X-Plane is not full screen)
        return monitors[min(monitors)] if monitors else xp.getScreenBoundsGlobal()

    def center(self: Self) -> None:
        """Move the window to the middle of the main monitor. (Positioning mode xp.WindowCenterOnMonitor would hold
        it there: it could not be dragged.)"""
        left, top, right, bottom = self.monitor()
        left = (left + right - self.WIDTH) // 2
        top = (top + bottom + self.HEIGHT) // 2
        xp.setWindowGeometry(self.win.windowID, left, top, left + self.WIDTH, top - self.HEIGHT)

    def cleanup(self: Self) -> None:
        """XPPython3 is stopping: the window and the logo's texture."""
        if self.logo is not None:
            import OpenGL.GL as GL                       # pylint: disable=import-outside-toplevel
            GL.glDeleteTextures(1, [self.logo[0]])
            self.logo = None
        if self._win is not None:
            self._win.delete()
            self._win = None

    @property
    def win(self: Self) -> Any:
        """The window (tools/standalone.py sets its own)."""
        return self._win

    @win.setter
    def win(self: Self, win: Any) -> None:
        """Set it up: its title font and style. Not in draw(): fonts cannot be added during a frame."""
        import imgui                                     # pylint: disable=import-outside-toplevel
        self._win = win
        win.setBackgroundAlpha(0.0)                      # (drawBackground() shows through)
        win.setScrolling(False)
        previous = imgui.get_current_context()
        imgui.set_current_context(win.imgui_context)
        try:
            io = imgui.get_io()
            io.ini_file_name = None                      # nothing to remember in X-Plane's imgui.ini
            path = font('Roboto-Bold.ttf')
            if self.BAND and os.path.exists(path):
                self.title_font = io.fonts.add_font_from_file_ttf(path, TITLE_SIZE)
                win.renderer.refresh_font_texture()
            style = imgui.get_style()
            style.window_border_size = 0
            style.frame_rounding = 5
            style.frame_padding = (10, 6)
            style.item_spacing = (8, 8)
            for color, value in ((imgui.COLOR_TEXT, WHITE),
                                 (imgui.COLOR_BUTTON, (0.19, 0.41, 0.60, 1.0)),
                                 (imgui.COLOR_BUTTON_HOVERED, (0.25, 0.53, 0.76, 1.0)),
                                 (imgui.COLOR_BUTTON_ACTIVE, (0.15, 0.33, 0.49, 1.0)),
                                 (imgui.COLOR_FRAME_BACKGROUND, (0.21, 0.29, 0.39, 1.0)),
                                 (imgui.COLOR_FRAME_BACKGROUND_HOVERED, (0.28, 0.38, 0.50, 1.0)),
                                 (imgui.COLOR_FRAME_BACKGROUND_ACTIVE, (0.32, 0.44, 0.58, 1.0)),
                                 (imgui.COLOR_CHECK_MARK, YELLOW + (1.0, )),
                                 (imgui.COLOR_SEPARATOR, (1.0, 1.0, 1.0, 0.15))):
                style.colors[color] = value
        finally:
            if previous is not None:
                imgui.set_current_context(previous)

    # ---- drawing ---------------------------------------------------------------

    def content(self: Self, imgui: Any, width: float) -> None:
        """The window's own ImGui, below the band (from y = HEADER; with BAND False, from the top); width: the window's."""
        raise NotImplementedError

    def draw(self: Self, windowID: Any, _refCon: Any) -> None:
        import imgui                                     # pylint: disable=import-outside-toplevel
        self.drawBackground(windowID)
        if self.BAND:
            self.drawHeading(imgui)
        self.content(imgui, imgui.get_window_width())

    def drawHeading(self: Self, imgui: Any) -> None:
        """On the light band, beside the logo."""
        x = MARGIN + 140 + MARGIN
        imgui.set_cursor_pos((x, 18))
        if self.title_font is not None:
            imgui.push_font(self.title_font)
        imgui.text_colored(self.HEADING, *NAVY)
        if self.title_font is not None:
            imgui.pop_font()
        imgui.set_cursor_pos((x, 60))
        imgui.text_colored(self.shorten(imgui, self.SUBHEADING, imgui.get_window_width() - x - 10), *NAVY)

    @staticmethod
    def shorten(imgui: Any, text: str, width: float) -> str:
        """text, its end left out if it is too wide."""
        if imgui.calc_text_size(text)[0] <= width:
            return text
        while text and imgui.calc_text_size(text + '...')[0] > width:
            text = text[:-1]
        return text + '...'

    @staticmethod
    def checkbox(imgui: Any, label: str, value: bool) -> tuple[bool, bool]:
        """A checkbox with its label close to it."""
        imgui.push_style_var(imgui.STYLE_ITEM_INNER_SPACING, (4, 4))
        changed, value = imgui.checkbox(label, value)
        imgui.pop_style_var()
        return changed, value

    @staticmethod
    def progressBar(imgui: Any, y: float, color: tuple, fraction: Optional[float], started: float = 0.0) -> None:
        """A thin bar across the window. fraction None: how far it is is not known, only that it is running (since
        started, time.monotonic()'s)."""
        left, right = MARGIN, imgui.get_window_width() - MARGIN
        draw_list = imgui.get_window_draw_list()
        draw_list.add_rect_filled(left, y, right, y + 4, imgui.get_color_u32_rgba(1.0, 1.0, 1.0, 0.10), 2)
        if fraction is None:
            length = (right - left) / 4
            at = (time.monotonic() - started) % 2.0 / 2.0 * (right - left + length) + left - length
            left, right = max(left, at), min(right, at + length)
        else:
            right = left + (right - left) * fraction
        if right > left:
            draw_list.add_rect_filled(left, y, right, y + 4, imgui.get_color_u32_rgba(*color), 2)

    @staticmethod
    def separator(imgui: Any, y: float) -> None:
        """A thin line across the window, inside its margins."""
        left, top = imgui.get_window_position()
        imgui.get_window_draw_list().add_line(left + MARGIN, top + y, left + imgui.get_window_width() - MARGIN,
                                              top + y, imgui.get_color_u32_rgba(1.0, 1.0, 1.0, 0.15))

    def drawBackground(self: Self, windowID: Any) -> None:
        """Behind the ImGui: OpenGL, in X-Plane's coordinates."""
        import OpenGL.GL as GL                           # pylint: disable=import-outside-toplevel
        left, top, right, bottom = xp.getWindowGeometry(windowID)
        middle = top - HEADER if self.BAND else top

        def quad(l: int, t: int, r: int, b: int, colors: tuple) -> None:
            """colors: of the top left, top right, bottom right and bottom left corners."""
            for color, x, y in zip(colors, (l, r, r, l), (t, t, b, b)):
                GL.glColor4f(*color, 1.0)
                GL.glVertex2f(x, y)

        xp.setGraphicsState(0, 0, 0, 0, 1, 0, 0)
        GL.glBegin(GL.GL_QUADS)
        quad(left, middle, right, bottom, (BODY_TOP, BODY_TOP, BODY_BOTTOM, BODY_BOTTOM))
        if self.BAND:
            quad(left, top, right, middle, (HEADER_LEFT, HEADER_RIGHT, HEADER_RIGHT, HEADER_LEFT))
            quad(left, middle, right, middle - 3, (YELLOW, ) * 4)
        GL.glEnd()
        if not self.BAND:
            return

        self.loadLogo()
        if self.logo is None:
            return
        texture, width, height = self.logo
        l, t = left + MARGIN, top - (HEADER - height) // 2
        xp.setGraphicsState(0, 1, 0, 0, 1, 0, 0)
        xp.bindTexture2d(texture, 0)
        GL.glColor4f(1.0, 1.0, 1.0, 1.0)
        GL.glBegin(GL.GL_QUADS)
        for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):    # (the first row of the texture is the top one)
            GL.glTexCoord2f(u, v)
            GL.glVertex2f(l + u * width, t - v * height)
        GL.glEnd()

    def loadLogo(self: Self) -> None:
        """The logo's texture, the first time: without it, the window is only plainer."""
        if self.logo is not None or self.logo_failed:
            return
        import OpenGL.GL as GL                           # pylint: disable=import-outside-toplevel
        try:
            width, height, pixels = read_png(LOGO)
            texture = xp.generateTextureNumbers(1)[0]
            xp.bindTexture2d(texture, 0)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
            GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
            GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA, width, height, 0, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE,
                            pixels)
            self.logo = (texture, width, height)
        except Exception as e:  # pylint: disable=broad-except
            self.logo_failed = True
            xp.log(f"{self.TITLE}: could not load {LOGO}: {e}")
