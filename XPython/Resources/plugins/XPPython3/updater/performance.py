"""The Performance window: the time each python plugin takes per frame. To see it without X-Plane (no plugins, so no
numbers but those --exec gives it):

    tools/standalone.py updater/performance.py:Performance --binding pyimgui --gl --size 500x300 --font-size 13 \\
        --font "<X-Plane>/Resources/fonts/Roboto-Regular.ttf"
"""
import time
from array import array
from collections import Counter, deque
from typing import Self, Any, Optional
from XPPython3 import xp
from XPPython3.updater.styled_window import StyledWindow, YELLOW
from XPPython3.xp_typing import XPLMCommandRef, XPLMCommandPhase

PLUGIN_MODULE_NAME = 0
ALL = 'All'

FRAMES = 10                                              # each number is the average of this many frames
HISTORY = 240                                            # the graph's length, in those

# The columns: getPluginStats()'s key, the heading, the color (of the heading, the bars and the cost), and the
# distance of its right edge from the window's.
COLUMNS = (('customw', 'XPWidgets', (0.45, 0.80, 0.55), 220),
           ('draw', 'Drawing Misc', (0.40, 0.68, 0.98), 135),
           ('fl', 'Flight Loop', YELLOW, 62))
PERCENT_RIGHT = 12

LEFT, TOP = 12, 8
ROW = 19                                                 # a plugin's height: its text, and the bar under it
TICK_SECONDS = 5                                         # the graph's time axis
GRAPH, GRAPH_LEFT = 34, 110                            # its height; left of it, the highest and average
GRAPH_PADDING = 2
TEXT = (0.92, 0.94, 0.97)
DIM = (0.65, 0.70, 0.76)


class Performance(StyledWindow):
    TITLE = "Python Plugins Performance"
    BAND = False
    FONT_SIZE = 13
    WIDTH = 500

    def __init__(self: Self) -> None:
        super().__init__()
        self.status_idx = 0
        self.stats: dict = {}
        self.frame_rate_period_dref = xp.findDataRef('sim/time/framerate_period')
        self.toggleCommandRef: Optional[XPLMCommandRef] = None
        self.plugins: list[str] = [ALL]
        self.history: deque[float] = deque(maxlen=HISTORY)     # usec per frame, all plugins ...
        self.ticks: deque[bool] = deque(maxlen=HISTORY)        # ... and whether TICK_SECONDS ended just before it
        self.last_tick = 0
        self.frame_period = 0.0
        # What draw() draws, worked out again only when the numbers change (it runs every frame, and is itself
        # among the times shown): [(x, y, color, text)], [(x1, y1, x2, y2, color)], and the graph's values
        self.texts: Optional[list[tuple]] = None
        self.bars: list[tuple] = []
        self.graph = array('f')

    def toggleCommand(self: Self, _inCommand: XPLMCommandRef, inPhase: XPLMCommandPhase, _inRefcon: Any) -> int:
        if inPhase == xp.CommandBegin:
            if self.win is not None and self.win.isVisible():
                self.win.setVisible(False)
                xp.setFlightLoopCallbackInterval(self.fLCallback, 0, 1, None)
            else:
                self.open()
                xp.setFlightLoopCallbackInterval(self.fLCallback, -1, 1, None)
        return 0

    def open(self: Self) -> None:
        """Show the window, as high as the enabled plugins need."""
        enabled = [x[PLUGIN_MODULE_NAME] for x in xp.getPluginDict().values() if not x[-1]]
        self.plugins = sorted(enabled, key=self.sortKey) + [ALL]
        self.HEIGHT = self.graphTop() + GRAPH + 34       # pylint: disable=invalid-name
        self.stats = {}
        self.status_idx = 0
        self.history.clear()
        self.ticks.clear()
        self.texts = None
        xp.getPluginStats()                              # (from now on: not the time since it was last closed)
        if self.win is None:
            self.createWindow()
            return
        left, top, _right, _bottom = xp.getWindowGeometry(self.win.windowID)
        xp.setWindowResizingLimits(self.win.windowID, self.WIDTH, self.HEIGHT, self.WIDTH, self.HEIGHT)
        xp.setWindowGeometry(self.win.windowID, left, top, left + self.WIDTH, top - self.HEIGHT)
        self.win.setVisible(True)
        xp.bringWindowToFront(self.win.windowID)

    def fLCallback(self: Self, *_args, **_kwargs) -> int:
        if self.win is None or not self.win.isVisible():  # (closed with its close box, too)
            return 0
        for plugin, times in xp.getPluginStats().items():
            total = self.stats.setdefault(plugin, dict.fromkeys(times, 0))
            for key, value in times.items():
                total[key] = total.get(key, 0) + value
        self.status_idx += 1
        if self.status_idx >= FRAMES:
            self.setStats({plugin: {key: value / FRAMES for key, value in times.items()}
                           for plugin, times in self.stats.items()}, xp.getDataf(self.frame_rate_period_dref))
            self.stats = {}
            self.status_idx = 0
        return -1

    def setStats(self: Self, stats: dict, frame_period: float) -> None:
        """The numbers to show: {plugin (None: all of XPPython3): {'fl', 'draw', 'customw': usec per frame}}, and
        the simulator's frame period (seconds)."""
        self.averages = {ALL if plugin is None else plugin: times for plugin, times in stats.items()}
        self.frame_period = frame_period
        tick = int(time.monotonic() / TICK_SECONDS)
        self.ticks.append(bool(self.history) and tick != self.last_tick)
        self.last_tick = tick
        self.history.append(sum(self.averages.get(ALL, {}).values()))
        self.texts = None

    # ---- drawing ---------------------------------------------------------------

    averages: dict = {}

    def rowTop(self: Self, index: int) -> int:
        """Below the headings; 'All', the last, a little apart."""
        return TOP + ROW + 2 + index * ROW + (6 if index == len(self.plugins) - 1 else 0)

    def graphTop(self: Self) -> int:
        return self.rowTop(len(self.plugins) - 1) + ROW + 8

    @staticmethod
    def sortKey(plugin: str) -> tuple[bool, str]:
        """By the name shown, XPPython3's own (I_PI_*) last."""
        name = plugin.split('.')[-1]
        return name.startswith('I_PI_'), name

    def names(self: Self) -> list[str]:
        """What to call self.plugins: the last part of the module's name (PythonPlugins.PI_Foo.PI_Foo: PI_Foo) --
        but all of it, if two have the same (e.g. an aircraft's copy of a plugin)."""
        last = [plugin.split('.')[-1] for plugin in self.plugins]
        count = Counter(last)
        return [name if count[name] == 1 else plugin for name, plugin in zip(last, self.plugins)]

    @staticmethod
    def shortenLeft(imgui: Any, name: str, width: float) -> str:
        """A module's name, its beginning left out if it is too wide."""
        if imgui.calc_text_size(name)[0] <= width:
            return name
        name = name.replace('Laminar Research', '.').replace('.plugins.PythonPlugins.', '...')
        if imgui.calc_text_size(name)[0] <= width:
            return name
        while len(name) > 1 and imgui.calc_text_size('...' + name)[0] > width:
            name = name[1:]
        return '...' + name

    def layout(self: Self, imgui: Any, width: float) -> None:
        """self.texts, bars and graph, from the numbers."""
        def color(rgb: tuple, alpha: float = 1.0) -> int:
            return imgui.get_color_u32_rgba(*rgb, alpha)

        def right(x: float, y: float, rgb: tuple, text: str) -> None:
            texts.append((x - imgui.calc_text_size(text)[0], y, color(rgb), text))

        texts: list[tuple] = []
        self.bars = []
        texts.append((LEFT, TOP, color(DIM), "Plugin (times in \xb5sec)"))    # (Latin-1's micro sign: in the font)
        for _key, label, rgb, edge in COLUMNS:
            right(width - edge, TOP, rgb, label)
        right(width - PERCENT_RIGHT, TOP, DIM, "%")

        everything = self.averages.get(ALL, {})
        total = sum(everything.values())
        for index, (plugin, name) in enumerate(zip(self.plugins, self.names())):
            y = self.rowTop(index)
            texts.append((LEFT, y, color(TEXT), self.shortenLeft(imgui, name, width - 300 - LEFT)))
            bar, end = y + ROW - 4, width - PERCENT_RIGHT
            self.bars.append((LEFT, bar, end, bar + 2, color((1.0, 1.0, 1.0), 0.07)))
            times = self.averages.get(plugin)
            if times is None:
                continue
            for key, _label, _rgb, edge in COLUMNS:
                right(width - edge, y, TEXT, f"{times[key]:.0f}")
            if total <= 0:
                continue
            right(end, y, TEXT, f"{100.0 * sum(times.values()) / total:.1f}%")
            x: float = LEFT
            for key, _label, rgb, _edge in COLUMNS:      # its share of the whole, by kind
                w = (end - LEFT) * times[key] / total
                if w > 0:
                    self.bars.append((x, bar, min(x + w, end), bar + 2, color(rgb)))
                x += w

        y = self.graphTop() + GRAPH + 10
        if self.frame_period > 0:
            texts.append((LEFT, y, color(TEXT), f"Current frame rate (in \xb5sec): {self.frame_period * 1000000:.0f} / "
                                                f"{1.0 / self.frame_period:4.1f} fps"))
            if total > 0:                                # the frame rate gained without python, by kind
                fps = [everything[key] / 1000000.0 / self.frame_period ** 2 for key, *_ in COLUMNS]
                parts: list[tuple[str, tuple]] = [("Cost: ", TEXT)]
                for i, (value, column) in enumerate(zip(fps, COLUMNS)):
                    parts += [(" + ", DIM)] if i else []
                    parts.append((f"{value:.1f}", column[2]))
                parts.append((f" = {sum(fps):.2f} fps", TEXT))
                left = width - PERCENT_RIGHT - sum(imgui.calc_text_size(text)[0] for text, _rgb in parts)
                for text, rgb in parts:
                    texts.append((left, y, color(rgb), text))
                    left += imgui.calc_text_size(text)[0]
        # The newest at the right: until there are enough, nothing at the left
        self.graph = array('f', [0.0] * (HISTORY - len(self.history)) + list(self.history))
        if self.history:
            y = self.graphTop()
            for label, value in (("Max", max(self.history)), ("Average", sum(self.history) / len(self.history))):
                texts.append((LEFT, y, color(DIM), label))
                right(GRAPH_LEFT - 10, y, DIM, f"{value:.0f}")
                y += ROW - 1
        # The time axis: a tick every TICK_SECONDS, moving along with the graph (plot_lines' points are evenly
        # spaced between its frame padding, GRAPH_PADDING)
        x, bottom = GRAPH_LEFT + GRAPH_PADDING, self.graphTop() + GRAPH
        step = (width - PERCENT_RIGHT - GRAPH_PADDING - x) / (HISTORY - 1)
        self.bars.append((x, bottom - 1, width - PERCENT_RIGHT - GRAPH_PADDING, bottom, color(DIM, 0.6)))
        for index, tick in enumerate(self.ticks, HISTORY - len(self.ticks)):
            if tick:
                at = round(x + index * step)
                self.bars.append((at, bottom - 6, at + 1, bottom, color(DIM)))
        self.texts = texts

    def content(self: Self, imgui: Any, width: float) -> None:
        if self.texts is None:
            self.layout(imgui, width)
        assert self.texts is not None
        imgui.set_cursor_pos((GRAPH_LEFT, self.graphTop()))
        imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, 0.0, 0.0, 0.0, 0.25)
        imgui.push_style_color(imgui.COLOR_PLOT_LINES, *DIM)
        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (GRAPH_PADDING, GRAPH_PADDING))
        imgui.plot_lines("##history", self.graph, scale_min=0.0, scale_max=max(1.0, *self.graph) * 1.1,
                         graph_size=(width - GRAPH_LEFT - PERCENT_RIGHT, GRAPH))
        imgui.pop_style_var()
        imgui.pop_style_color(2)
        draw_list = imgui.get_window_draw_list()
        for bar in self.bars:
            draw_list.add_rect_filled(*bar)
        for text in self.texts:
            draw_list.add_text(*text)
