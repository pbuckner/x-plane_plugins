ImGee Tooltips
==============

.. py:module:: imgee.timed_tooltip

To use::

  from imgui_bundle import imgui
  import imgee
  imgee.timed_tooltip.text_md("...")
  # or
  from imgee import timed_tooltip

ImGee tooltips stay put:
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

* **Wrapping**: Normally, tooltips wrap based on the *default_wrap_width*, defined by the default :class:`TooltipConfig` (or the *config* passed
  in with the function).
  Tooltips *also* wrap for each new line in tooltip text, and will wrap to fit the screen. You can turn off wrapping, except at
  line breaks, by setting ``wrap=False``.

* **Toggle**:  Normally, a tooltip shows once the mouse has rested on the item for *hover_delay_cycles*, and hides when the mouse
  a) leaves the item, b) when the item is clicked, or c) after its display time. With ``toggle_on_click=True``, a click on the item
  also shows the tooltip at once, and the next click hides it. This can be useful on small ``ⓘ`` information links. (Set
  *hover_delay_cycles* negative in its config for a tooltip shown only by clicking.) Some ImGee widgets already work this
  way: :func:`imgee.button`, :func:`imgee.icon`, :func:`imgee.badge`, :func:`imgee.kbd`, :func:`imgee.knob` and the
  mouse-wheel controls. The parameter default, ``toggle_on_click=None``, leaves the toggle behavior to the item's
  default behavior; ``toggle_on_click=False`` turns toggle off. You'll rarely set this parameter. (The proxy
  functions take plain True / False, and a click counts only when you pass *is_clicked*: see `Tooltips for Any Item`_.)

* **Config**: Each function takes an optional *config*: a :class:`TooltipConfig` for that tooltip alone. Without one, the default
  set by :func:`set_default_tooltip_config` is used, or ImGee's built-in one. Each returns True while the tooltip is
  shown.

Tooltips for the Preceding Item
-------------------------------

.. py:function:: text(text, wrap=True, toggle_on_click=None, config=None) -> bool
                 text_md(text, wrap=True, toggle_on_click=None, config=None) -> bool

   :param str text: plain or markdown text
   :param bool wrap: True: wrapped at the config's width (``default_wrap_width``); False: never wrapped, each line of
      the text one line of the tooltip -- for preformatted text such as a traceback
   :param bool | None toggle_on_click: True: a click on the item shows or hides the tooltip at once; False: never;
      None: as the item decides
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool -- True while the tooltip is shown

   A plain-text, or markdown-text tooltip for the preceding item::

     imgui.button("Engine")
     imgee.timed_tooltip.text("Toggle display of engine EGT")
     imgee.timed_tooltip.text_md("**Toggle** display of engine <color=red>EGT</color>")
   
   .. image:: /images/imgee_tooltip_text.png

   .. image:: /images/imgee_tooltip_text_md.png
   

.. py:function:: stationary_tooltip(str_id, toggle_on_click=None, is_clicked=None, config=None)

   :param str | int str_id: A unique id for the tooltip
   :param bool | None toggle_on_click: As :func:`text`
   :param bool | None is_clicked: Whether the item was clicked this frame (None: ``imgui.is_item_clicked()``)
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: a context manager giving True while the tooltip is shown

   A stationary tooltip for the preceding item, with any ImGui content. Be sure to include the *shown* conditional
   to draw the content when True. The content is not wrapped for you: use ``imgui.text_wrapped()`` (with
   ``imgui.push_text_wrap_pos()``) for long text.
   This safely implements :func:`begin_stationary_tooltip` / :func:`end_stationary_tooltip`::

     imgui.button("Engine")
     with imgee.timed_tooltip.stationary_tooltip("engine_tip") as shown:
         if shown:
             imgui.text(f"EGT: {egt:.0f} C")
             imgui.progress_bar(egt / 900, imgui.ImVec2(150, 14))

   .. image:: /images/imgee_stationary_tooltip.gif
              
   The same without the context manager:

   .. py:function:: begin_stationary_tooltip(str_id, toggle_on_click=None, is_clicked=None, config=None) -> bool

      :param str | int str_id: A unique id for the tooltip
      :param bool | None toggle_on_click: As :func:`text`
      :param bool | None is_clicked: Whether the item was clicked this frame (None: ``imgui.is_item_clicked()``)
      :param TooltipConfig | None config: Tooltip configuration (None: the default)

      A stationary tooltip for the preceding item, with any ImGui content. When it returns True, draw the content,
      then call :func:`end_stationary_tooltip` with the same id::

        imgui.button("Engine")
        if imgee.timed_tooltip.begin_stationary_tooltip("engine_tip"):
            imgui.text(f"EGT: {egt:.0f} C")
            imgui.progress_bar(egt / 900, imgui.ImVec2(150, 14))
            imgee.timed_tooltip.end_stationary_tooltip("engine_tip")

   .. py:function:: end_stationary_tooltip(str_id=None) -> None

      :param str | int | None str_id: The id given to the begin call (here or in `Tooltips for Any Item`_); None: the most recent one

      End a tooltip whose begin call returned True.


Tooltips for Any Item
---------------------

The functions above work for the ImGui item drawn just before them. The following *proxy* functions
determine the trigger state for the tooltip explicitly -- for example for a disabled item, which ImGui does not report as hovered.

.. py:function:: text_proxy(str_id, is_hovered, text, wrap=True, toggle_on_click=False, is_clicked=False, config=None) -> bool
                 text_md_proxy(str_id, is_hovered, text, wrap=True, toggle_on_click=False, is_clicked=False, config=None) -> bool

   :param str | int str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :param bool is_hovered: Trigger display of tooltip (see below).
   :param str text: plain or markdown text
   :param bool wrap: As :func:`text`
   :param bool toggle_on_click: True: a click (*is_clicked*) shows or hides the tooltip at once; False: a click only hides it
   :param bool is_clicked: Whether to count this frame as a click, which hides a shown tooltip (see *toggle_on_click*)
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: bool -- True while the tooltip is shown

   Your code determines the trigger for displaying the tooltip. It could be as simple as using
   :func:`imgui.is_item_hovered(imgui.HoveredFlags_.allow_when_disabled)<imgui.is_item_hovered>`, which looks
   at the previous item *even when the item is disabled*.

   Or, get current mouse position and calculate a hot spot, perhaps over part of an image or drawing. In
   this case, add *is_clicked* to hide on click::

     mx, my = imgui.get_mouse_pos()
     hot = imgui.is_window_hovered() and x0 <= mx < x1 and y0 <= my < y1
     is_clicked = hot and imgui.is_mouse_clicked(0)  # hide on click?
     imgee.timed_tooltip.text_proxy("tt", hot, "This is a tooltip", is_clicked=is_clicked)

.. py:function:: stationary_tooltip_proxy(str_id, is_hovered, toggle_on_click=False, is_clicked=False, config=None)

   :param str | int str_id: A unique id for the tooltip
   :param bool is_hovered: As :func:`text_proxy`
   :param bool toggle_on_click: As :func:`text_proxy`
   :param bool is_clicked: As :func:`text_proxy`
   :param TooltipConfig | None config: Tooltip configuration (None: the default)
   :return: a context manager giving True while the tooltip is shown

   As :func:`stationary_tooltip`, with the trigger given as for :func:`text_proxy`. Be sure to include the *shown*
   conditional to draw the content when True.
   This safely implements :func:`begin_stationary_tooltip_proxy` / :func:`end_stationary_tooltip`.

   .. py:function:: begin_stationary_tooltip_proxy(str_id, is_hovered, toggle_on_click=False, is_clicked=False, config=None) -> bool

      :param str | int str_id: A unique id for the tooltip
      :param bool is_hovered: As :func:`text_proxy`
      :param bool toggle_on_click: As :func:`text_proxy`
      :param bool is_clicked: As :func:`text_proxy`
      :param TooltipConfig | None config: Tooltip configuration (None: the default)

      As :func:`begin_stationary_tooltip`, with the trigger given as for :func:`text_proxy`.


Other Functions
---------------

.. py:function:: clear_active_tooltip() -> None

   Close any tooltip shown in the current window.

.. py:function:: mark_item_interacted(hash_id=0, config=None) -> None

   :param int hash_id: The item's ImGuiID (0: the preceding item)
   :param TooltipConfig | None config: Tooltip configuration (None: the default)

   Tell the tooltips that the user has used an item -- as ImGee's own widgets do when they are clicked, dragged
   or wheeled. Its tooltip closes and stays hidden as set by :attr:`TooltipConfig.suppress_after_interaction`.
   Call it after your own control, when it changes.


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


.. py:function:: get_default_font_scale_policy() -> TooltipFontScalePolicy

   :return: TooltipFontScalePolicy

   How tooltips scale their text with the window's font (:class:`TooltipFontScalePolicy`).

.. py:function:: set_default_font_scale_policy(policy) -> None

   :param TooltipFontScalePolicy policy: How tooltip text scales with the window's font

   Set how tooltips scale their text with the window's font.

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.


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
      6; a negative value disables hovering altogether, for tooltips shown only by clicking (``toggle_on_click=True``).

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

   .. py:attribute:: suppress_after_interaction
      :type: bool

      After the item is clicked, dragged, wheeled or typed into, show no tooltip until the mouse leaves it and
      *dismiss_cooldown_sec* has passed (default True).

   .. py:attribute:: dismiss_cooldown_sec
      :type: float

      Seconds after the last interaction before hovering shows the tooltip again (default 5.0; 0 or less: as soon as
      the mouse leaves the item). A tooltip whose text changes shows at once.

   .. py:attribute:: pin_click_toggled_tooltips
      :type: bool

      Tooltips opened by clicking stay longer, by *click_pin_timeout_multiplier* (default True).

   .. py:attribute:: click_pin_timeout_multiplier
      :type: float

      How much longer a clicked-open tooltip stays (default 2.0, not below 1.0).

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

