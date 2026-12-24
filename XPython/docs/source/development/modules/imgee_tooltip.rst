ImGee Tooltips
==============

.. py:module:: imgee.timed_tooltip

To use::

  from imgui_bundle import imgui
  import imgee
  imgee.timed_tooltip.text_md("...")
  # or
  from imgee import timed_tooltip

Tooltips which stay put.
ImGui's own tooltips follow the mouse every frame; an ImGee tooltip appears after a short dwell, then stays where it
appeared, so it can be read comfortably. It is kept inside the window, closes when the mouse leaves the item (after a
short grace period) or the mouse wheel moves, and closes on its own after a time which grows with the length of its
text.

Call a tooltip function right after the item it describes::

  imgui.button("GPWS")
  imgee.timed_tooltip.text_md("### Ground Proximity Warning\n"
                              "* **Terrain ahead**: pull up\n"
                              "* **Glideslope**: deviation exceeds 1.3 dots")

Timing is counted in frames (*cycles*), not seconds.

Each function takes an optional *config*: a :class:`TooltipConfig` for that tooltip alone. Without one, the default
set by :func:`set_default_tooltip_config` is used, or ImGee's built-in one. Each returns True while the tooltip is
shown.

Tooltips for the Preceding Item
-------------------------------

.. py:function:: text(text, config=None) -> bool

   :param str text: Text
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool -- True while the tooltip is shown

   A plain-text tooltip for the preceding item.

.. py:function:: text_unformatted(text, config=None) -> bool

   :param str text: Text
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool

   As :func:`text`, for preformatted text such as a traceback (never wrapped).

.. py:function:: text_md(markdown_text, config=None) -> bool

   :param str markdown_text: Markdown text
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool

   A Markdown tooltip for the preceding item.

.. py:function:: text_md_unformatted(markdown_text, config=None) -> bool

   :param str markdown_text: Markdown text
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool

   As :func:`text_md`.

   Aliases:

   .. py:function:: timed_tooltip.markdown.text_unformatted(...)
                    markdown.timed_tooltip.text_unformatted(...)

.. py:function:: text_md_link(markdown_text, config=None) -> bool

   :param str markdown_text: Markdown text
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool

   As :func:`text_md`; in addition, clicking the item shows or hides the tooltip at once. Useful on
   small ``(i)``-style information links.

.. py:function:: text_link(text, config=None) -> bool

   :param str text: Text
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool

   As :func:`text`; in addition, clicking the item shows or hides the tooltip at once.

.. py:function:: timed_tooltip_md(text, config=None) -> bool

   :param str text: Text
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool

   As :func:`text_md`.

.. py:function:: toggle_on_click(enable=True) -> None

   :param bool enable: False: clicking does not show the tooltip

   Make the preceding item show its tooltip at once when clicked, and hide it on the next click (hovering still
   shows it after the usual delay)::

     imgui.button("Engine")
     imgee.timed_tooltip.toggle_on_click()
     imgee.timed_tooltip.text("N1 92%, EGT 640")


C++ also names the Markdown tooltips in sub-namespaces, available here as sub-modules:
``timed_tooltip.markdown`` (``ImGui::TimedTooltip::Markdown``, also ``timed_tooltip.md``) and
``imgee.markdown.timed_tooltip`` (``ImGui::Markdown::TimedTooltip``):

.. py:currentmodule:: imgee.timed_tooltip.markdown

.. py:function:: text(markdown_text, config=None) -> bool

   :param str markdown_text: Markdown text
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool

   As :func:`~imgee.timed_tooltip.text_md` (``ImGui::TimedTooltip::Markdown``).

.. py:function:: text_link(markdown_text, config=None) -> bool

   :param str markdown_text: Markdown text
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool

   As :func:`~imgee.timed_tooltip.text_md_link` (``ImGui::TimedTooltip::Markdown``).

.. py:currentmodule:: imgee.markdown.timed_tooltip

.. py:function:: text(markdown_text, config=None) -> bool

   :param str markdown_text: Markdown text
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool

   As :func:`timed_tooltip.text_md <imgee.timed_tooltip.text_md>` (``ImGui::Markdown::TimedTooltip``).

.. py:function:: text_link(markdown_text, config=None) -> bool

   :param str markdown_text: Markdown text
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool

   As :func:`timed_tooltip.text_md_link <imgee.timed_tooltip.text_md_link>` (``ImGui::Markdown::TimedTooltip``).

.. py:currentmodule:: imgee.timed_tooltip


Tooltips for Any Item
---------------------

The functions above work for the ImGui item drawn just before them. These take the item's identity and hover state
explicitly -- for example for a disabled item, which ImGui does not report as hovered.

.. py:function:: text_proxy(str_id, is_hovered, text, config=None) -> bool

   :param str | int str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :param bool is_hovered: Whether the item is hovered (e.g. ``imgui.is_item_hovered()``)
   :param str text: Text
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool

   A tooltip for any item: you give its id and whether it is hovered. For example, for a disabled item, which ImGui
   does not report as hovered::

     imgui.begin_disabled(not self.can_revert)
     imgui.button("Revert")
     imgui.end_disabled()
     imgee.timed_tooltip.text_proxy("##revert_tip", imgui.is_item_hovered(imgui.HoveredFlags_.allow_when_disabled),
                                    "Back to the last saved version")

.. py:function:: text_md_proxy(str_id, is_hovered, markdown_text, config=None, is_clicked=False, toggle_on_click=False) -> bool

   :param str | int str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :param bool is_hovered: Whether the item is hovered (e.g. ``imgui.is_item_hovered()``)
   :param str markdown_text: Markdown text
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :param bool is_clicked: Whether the item was clicked this frame
   :param bool toggle_on_click: True: a click shows or hides the tooltip
   :return: bool

   As :func:`text_proxy`, with Markdown text.

.. py:function:: text_proxy_toggle(id, is_hovered, toggle_on_click, text) -> bool

   :param int id: Item id (``int`` ImGuiID)
   :param bool is_hovered: Whether the item is hovered (e.g. ``imgui.is_item_hovered()``)
   :param bool toggle_on_click: True: a click shows or hides the tooltip
   :param str text: Text
   :return: bool

   As :func:`text_proxy`, optionally shown or hidden by clicking.


Custom Content
--------------

.. py:function:: begin_stationary_tooltip(str_id, config_override=None) -> bool

   :param str | int str_id: A unique id for the tooltip
   :param TooltipConfig | None config_override: Configuration (None: the default)

   A stationary tooltip for the preceding item, with any ImGui content. When it returns True, draw the content,
   then call :func:`end_stationary_tooltip` with the same id::

     imgui.button("Engine")
     if imgee.timed_tooltip.begin_stationary_tooltip("engine_tip"):
         imgui.text(f"EGT: {egt:.0f} C")
         imgui.progress_bar(egt / 900, imgui.ImVec2(150, 14))
         imgee.timed_tooltip.end_stationary_tooltip("engine_tip")

.. py:function:: begin_stationary_tooltip_proxy(str_id, is_hovered, config_override=None) -> bool

   :param str | int str_id: A unique id for the tooltip
   :param bool is_hovered: Whether the item counts as hovered
   :param TooltipConfig | None config_override: Configuration (None: the default)

   As :func:`begin_stationary_tooltip`, for any item (see `Tooltips for Any Item`_).

.. py:function:: end_stationary_tooltip(str_id=None) -> None

   :param str | int | None str_id: The id given to the begin call; None: the most recent one

   End a tooltip whose begin call returned True.

.. py:function:: clear_active_tooltip() -> None

   Close any tooltip shown in the current window.


Configuration
-------------

.. py:function:: set_default_tooltip_config(config) -> None

   :param TooltipConfig | None config: The configuration; None: ImGee's built-in one

   Use *config* for every tooltip which is not given its own -- in every window. A copy is kept, so later changes
   to *config* have no effect until it is set again.

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.

.. py:function:: get_default_tooltip_config() -> TooltipConfig | None

   :return: A copy of the configuration set with :func:`set_default_tooltip_config`, or None.

.. py:function:: get_current_tooltip_config() -> TooltipConfig

   :return: TooltipConfig

   A copy of the configuration in use: the one set with :func:`set_default_tooltip_config`, or ImGee's built-in one.
   Change the copy and pass it to a tooltip, or set it as the default.

   Alias:

   .. py:function:: get_config(...)

.. py:function:: get_default_font_scale_policy() -> TooltipFontScalePolicy

   :return: TooltipFontScalePolicy

   How tooltips scale their text with the window's font (:class:`TooltipFontScalePolicy`).

.. py:function:: set_default_font_scale_policy(policy) -> None

   :param TooltipFontScalePolicy policy: How tooltip text scales with the window's font

   Set how tooltips scale their text with the window's font.

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.

   Alias:

   .. py:function:: set_font_scale_policy(...)


.. py:class:: TooltipConfig()

   A tooltip configuration. Start from the one in use, change what you need, and pass it to a tooltip function or
   set it as the default::

     cfg = imgee.timed_tooltip.get_current_tooltip_config()     # (a copy)
     cfg.hover_delay_cycles = 10                                # appear sooner
     cfg.bg_color = (0.15, 0.15, 0.18, 1.0)
     imgee.timed_tooltip.set_default_tooltip_config(cfg)

   Also available as ``timed_tooltip.Config``. ``copy.copy()`` makes an independent copy.

   Timings are in frames (*cycles*); sizes in pixels.

   .. py:attribute:: hover_delay_cycles
      :type: int

      Frames the mouse must rest on the item before the tooltip appears (default 25). Values from 0 to 5 are treated as
      6; a negative value disables hovering altogether, for tooltips shown only by clicking (:func:`text_md_link`).

   .. py:attribute:: max_display_cycles
      :type: int

      Frames before the tooltip closes on its own, before allowing extra time for tall content (default 504); negative: never.

   .. py:attribute:: grace_period_cycles
      :type: int

      Frames the mouse may be off the item before the tooltip closes (default 12).

   .. py:attribute:: size_skew_multiplier
      :type: float

      Extra frames of display per pixel of content height, so long tooltips stay longer (default 0.5, at most 0.875).

   .. py:attribute:: enable_wiggle_latch
      :type: bool

      Keep the tooltip open while the mouse moves slightly (default True).

   .. py:attribute:: default_wrap_width
      :type: float

      Width at which text wraps; short text shrinks to fit (default 360).

   .. py:attribute:: min_wrap_width
      :type: float

      Narrowest wrap width (default 240).

   .. py:attribute:: max_wrap_width
      :type: float

      Widest wrap width (default 600).

   .. py:attribute:: padding
      :type: imgui.ImVec2

      Space around the content (default (8, 6)). Set it from an :class:`imgui.ImVec2` or a tuple.

   .. py:attribute:: item_spacing
      :type: imgui.ImVec2

   .. py:attribute:: frame_padding
      :type: imgui.ImVec2

   .. py:attribute:: indent_spacing
      :type: float

   .. py:attribute:: bullet_spacing
      :type: float

   .. py:attribute:: font_scale_policy
      :type: TooltipFontScalePolicy

      How the text follows the window's font scale: see :class:`TooltipFontScalePolicy`.

   .. py:attribute:: font_scale_multiplier
      :type: float

      Relative text size (default 1.0, not below 0.9).

   .. py:attribute:: font_scale
      :type: float

      0 (the default): automatic, by *font_scale_policy*; otherwise an absolute scale, 0.75 to 2.25.

   .. py:attribute:: bg_color
      :type: imgui.ImVec4

      Background color (default: a yellow "sticky note", (1.0, 0.95, 0.6, 1.0)). Set it from an :class:`imgui.ImVec4` or a tuple.

   .. py:attribute:: border_color
      :type: imgui.ImVec4

   .. py:attribute:: text_color
      :type: imgui.ImVec4

      Text color (default: black).


.. py:class:: TooltipFontScalePolicy

   Values for :attr:`TooltipConfig.font_scale_policy`: *damped* (the default) grows the text with the window's font
   scale, but less and less as it gets larger; *fixed_chrome* keeps it at normal size; *linear_inherit* scales it
   exactly with the window's font scale.

   .. py:attribute:: damped
      :value: 0

   .. py:attribute:: fixed_chrome
      :value: 1

   .. py:attribute:: linear_inherit
      :value: 2

