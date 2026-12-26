"""Tooltips that stay up longer, for long help text (Canvas's and Console's Hints).

ImGee's timed tooltip hides after max_display_cycles frames, plus size_skew_multiplier frames per pixel of the
tooltip's height. long_md() doubles the first; the second is capped by ImGee at 0.875, so it goes there
(from the default 0.5): a long tooltip stays up nearly twice as long as usual.
"""
from typing import Optional

from imgee import timed_tooltip

_long: Optional[timed_tooltip.TooltipConfig] = None


def _long_config() -> timed_tooltip.TooltipConfig:
    global _long  # pylint: disable=global-statement
    if _long is None:
        cfg = timed_tooltip.get_current_tooltip_config()      # (a copy)
        cfg.max_display_cycles = cfg.max_display_cycles * 2
        cfg.size_skew_multiplier = min(cfg.size_skew_multiplier * 2, 0.875)   # (ImGee's upper limit)
        _long = cfg
    return _long


def long_md(markdown: str) -> bool:
    """timed_tooltip.text_md() for the last item, displayed about twice as long."""
    return timed_tooltip.text_md(markdown, config=_long_config())
