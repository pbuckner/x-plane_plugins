ImGee Widgets
=============

.. py:currentmodule:: imgee

To use::

  from imgui_bundle import imgui
  import imgee

Immediate-mode widgets which extend ImGui's own: call them from your draw callback, as you would call ``imgui``.
Value widgets return ``(changed, value)``::

  changed, self.volume = imgee.slider("Volume", self.volume, 0.0, 1.0, 0.8)
  if changed:
      xp.setDataf(self.volumeRef, self.volume)

Most widgets also respond to the mouse wheel while hovered: :kbd:`Shift` (or :kbd:`Option`) for fine steps,
:kbd:`Ctrl` (or :kbd:`Cmd`) for coarse steps. In a window which scrolls, the wheel scrolls the window instead
(see :func:`set_mouse_wheel_auto_defeat`).

The widgets include:

.. rst-class:: compact

* `Toggle Switches`_
* `Sliders, Drags and Combos`_
* `Mouse Wheel`_
* `Knobs`_
* `Timers and Spinners`_
* `Links, Buttons, Selectables`_
* `Pulldowns, Popups and Menus`_
* `Copy Buttons`_
* `File Dialogs`_
* `Types`_

Toggle Switches
---------------

.. py:function:: toggle_button(label, v, size=None, item_tooltips=None, allow_mouse_wheel=True, hover_cursor=imgui.MouseCursor_.hand) -> tuple[bool, bool]

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param bool | int v: Enabled
   :param imgui.ImVec2 | None size: Size of the widget in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: from the font)
   :param list[str, str] | None item_tooltips: Markdown strings for [disabled, enabled].
   :param bool allow_mouse_wheel: True: the mouse wheel changes the value too
   :param imgui.MouseCursor\_ hover_cursor: Cursor on hover
   :return: [changed: bool, value: bool]                            

   An animated on / off switch: a modern replacement for a checkbox::

     changed, self.preview = imgee.toggle_button("Live Preview", self.preview,
                                                 item_tooltips=("Preview is OFF", "Preview is ON"))

   .. image:: /images/imgee_widget_toggle_button.gif
      :scale: 100%

.. py:function:: toggle_buttons(label, v, label_off, label_on, size=None, item_tooltips=None, allow_mouse_wheel=True, hover_cursor=imgui.MouseCursor_.hand) -> tuple[bool, bool]

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param bool | int v: Selected segment: false (*label_off*) or true (*label_on*)
   :param str label_off: Text of the first (Off, 0) segment
   :param str label_on: Text of the second (On, 1) segment
   :param imgui.ImVec2 | None size: Size of each segment in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: from the text)
   :param list[str, str] | None item_tooltips: Markdown strings for [off, on]
   :param bool allow_mouse_wheel: True: the mouse wheel changes the value too
   :param imgui.MouseCursor\_ hover_cursor: Cursor on hover
   :return: [changed: bool, value: bool]                            

   A joined, two-segment selector::

     changed, self.preview = imgee.toggle_buttons("Live Preview", self.preview, "off", "on")

   .. image:: /images/imgee_widget_toggle_buttons.gif
      :scale: 100%

.. py:function:: toggle_buttons_ex(label, v, label_off, label_on, size=None, item_tooltips=None, allow_mouse_wheel=True, hover_cursor=imgui.MouseCursor_.hand) -> tuple[bool, bool, int]

   :return: [changed: bool, value: bool, segment: int]                            

   Same as :func:`toggle_buttons`, and also returns the segment under the mouse: -1 none, 0 Off, 1 On (over the label, or
   just after a mouse-wheel step: the selected one). Useful for a hint of your own instead of *item_tooltips*::

     changed, self.metric, hovered = imgee.toggle_buttons_ex("##units", self.metric, "Imperial", "Metric")
     if hovered >= 0:
         imgui.text_disabled(("feet, knots, inHg", "meters, km/h, hPa")[hovered])

   .. image:: /images/imgee_toggle_buttons_ex.gif
      :scale: 100%

Toggle Switch Settings
++++++++++++++++++++++

Settings, for every window:

.. py:function:: set_default_toggle_button_scale(scale) -> None

   :param float scale: Scale factor

   Scale every toggle switch drawn afterwards (1.0: ImGee's size).

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.

.. py:function:: set_default_toggle_button_colors(col_on=None, col_off=None, col_thumb=None) -> None

   :param Color | None col_on: Track :ref:`imgee-color` when on (None: the theme's)
   :param Color | None col_off: Track :ref:`imgee-color` when off (None: the theme's)
   :param Color | None col_thumb: Thumb :ref:`imgee-color` (None: the theme's)

   Colors of every toggle switch drawn afterwards (None: the theme's).

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.


Sliders, Drags and Combos
-------------------------

ImGui's controls, also adjusted by the mouse wheel. Give one a *v_default* (*default_item* for :func:`combo`) and a
small **reset button** follows it: clicking it sets the control to *v_default*; clicking it again goes back to the
value you had -- a one-click A/B comparison. The button is dimmed while the
value is already the default. Without *v_default* (None, the default) there is no reset button.

.. py:function:: slider(label, v, v_min, v_max, ...)
                 slider_int(label, v, v_min, v_max, ...)
                 slider_percent(label, v, v_min, v_max, ...)                 

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param v: Value
   :param v_min: Minimum value, Defaults to 0.0 for :func:`slider_percent`, required parameter otherwise
   :param v_max: Maximum value, Defaults to 1.0 for :func:`slider_percent`, required parameter otherwise
   :param Optional v_default: Value the reset button sets (Default is None: no reset button)
   :param str format: printf format of the value. For default see text
   :param int flags: ImGui flags of the underlying control :class:`imgui.SliderFlags_` value. Defaults to 0
   :param float wheel_step: Change per wheel notch (The default is 0: use ImGee's default. For :func:`slider_int` default is 1)
   :param str | None reset_tooltip: Reset button tooltip (The default is None: use ImGee's default text)
   :return: [changed: bool, value: int | float]

   A slider, also adjusted by the mouse wheel. With *v_default*, a reset button follows it: a click sets
   *v_default*, a second click goes back to the value you had (a one-click A/B comparison)::

     changed, self.gamma = imgee.slider("Display Gamma", self.gamma, 1.0, 3.0, 2.2, "%.2f")

   ``slider()`` returns a float and uses "%.3f" as format. |br|
   ``slider_int()`` returns an int and uses "%d" as format. |br|
   ``slider_percent()`` returns a float and uses "%.0f%%" as format.

   .. image:: /images/imgee_sliders.png
      :scale: 50%

.. py:function:: drag(label, v, ...)
                 drag_int(label, v, ...)

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param float | int  v: Value
   :param float v_speed: Change in value per pixel dragged, default is 1.0
   :param float v_min: Minimum value: default is 0
   :param float v_max: Maximum value: default is 0
   :param float | None v_default: Value the reset button sets (The default is None: no reset button)
   :param str format: printf format of the value. See text
   :param int flags: ImGui flags of the underlying control :class:`imgui.SliderFlags_` value. Default is 0
   :param float wheel_step: Change in value per wheel notch (Default is 0: use ImGee's default)
   :param str | None reset_tooltip: Reset button tooltip (Default is None: use ImGee's default)
   :return: [changed: bool, value: float | int]

   As :func:`slider`, as a drag box (drag left / right to change it). ``v_min == v_max == 0``: no limits.
   With *v_default*, a reset button follows the widget: a click sets *v_default*.
   Double click to type value into field. (You may type a number outside the range.)

   .. image:: /images/imgee_drags.png
      :scale: 50%
              
.. py:function:: combo(label, current_item, items, ...)

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param int current_item: Selected index
   :param list[str] items: Choices
   :param int | None default_item: Index the reset button sets (Default is None: no reset button)
   :param int popup_max_height_in_items: Popup height in items (Default is -1: use ImGui's default)
   :param bool wrap: The wraps at the ends (Default is False)
   :param str | None reset_tooltip: Reset button tooltip (Default is None: use ImGee's default)
   :param list[str] | None item_tooltips: Markdown tooltips, one string per choice, in order. Default is None
   :param imgui.MouseCursor\_ hover_cursor: Default is resize_ns.
   :param imgui.MouseCursor\_ popup_cursor: Cursor over the open list. Default is resize_ns.
   :return: [changed: bool, current_item: int]

   A combo box whose choice the mouse wheel steps through, closed or open; each choice may have a tooltip. With
   *default_item*, a reset button follows it, as for :func:`slider`::

     changed, self.baro = imgee.combo("Baro", self.baro, ["STD", "QNH", "QFE"], 0,
                                      item_tooltips=["29.92 inHg", "Local altimeter", "Field elevation 0"])

   .. image:: /images/imgee_combo.gif                                      
      :scale: 100%

.. py:function:: checkbox(label, v, ...)

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param bool | int v: Value
   :param bool wrap: wrap around at the ends, default is False
   :param bool only_over_box: Mouse must be over checkbox for wheel to change (default is True). False: wheel also work over label.
   :param imgui.MouseCursor\_ hover_cursor: Cursor on hover. Default is resize_ns
   :return: [changed: bool, value: bool]

   Same as :func:`imgui.checkbox`, but supports mouse wheel and custom cursor. All support clicking on checkbox or label.

   .. image:: /images/imgee_checkbox.png
      :scale: 50%

.. py:function:: get_default_checkbox_scale() -> float
                 set_default_checkbox_scale(scale) -> None

   :param float scale: Size of the check box relative to ImGui's (default 0.85; 1.0: ImGui's size)

   Size of the box of every :func:`checkbox` drawn afterwards, so it matches the height of the controls around it.

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.


The Reset Button
++++++++++++++++

.. py:function:: reset_button(str_id, is_modified=True, width=0.0, abutting=False, reset_label=None, is_restore_mode=False, restore_label=None) -> bool

   :param str str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :param bool is_modified: Value differs from its default (False: dimmed)
   :param float width: Width in pixels (0: square)
   :param bool abutting: True: joined to the preceding control
   :param str | None reset_label: Text instead of the reset arrow
   :param bool is_restore_mode: True: the restore arrow (second click of the A/B toggle)
   :param str | None restore_label: Text instead of the restore arrow
   :return: bool

   ImGee's reset button by itself (↺, and ↻ in restore mode), for your own controls. Returns True when clicked: you will have
   to reset (or restore) the value. *str_id* parameter is not a label.

Combo / Reset Settings
++++++++++++++++++++++

.. py:function:: get_default_combo_arrow_style() -> ComboArrowStyle
                 set_default_combo_arrow_style(style) -> None

   :param ComboArrowStyle style: Arrow style: enumeration from :class:`ComboArrowStyle`

   How every wheel combo draws its arrow (:class:`ComboArrowStyle`) when combo box is closed.

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.

.. py:function:: get_reset_button_undo_enabled() -> bool
                 set_reset_button_undo_enabled(enabled) -> None

   Turn the reset buttons' second-click restore (the A/B toggle) on or off, for every window.

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.

.. py:function:: get_default_reset_button_label() -> str | None
                 set_default_reset_button_label(reset_label, restore_label=None) -> None

   :param str reset_label: Reset button text (None: ImGee's vector arrow)
   :param str | None restore_label: Restore button text (None: ImGee's vector arrow)

   Get/Set Text for every reset (and restore) button instead of ImGee's vector arrows.

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.

Mouse Wheel
-----------

Mouse Wheel for Any Item
++++++++++++++++++++++++

These add the mouse wheel to the ImGui item drawn just before them:

.. py:function:: adjust_item_on_mouse_wheel(v, v_min, v_max, step=0.0, set_cursor=True) -> tuple[bool, float]

   :param float v: Value
   :param float v_min: Minimum
   :param float v_max: Maximum
   :param float step: Change per notch (0: 2% of the range)
   :param bool set_cursor: True: show a resize cursor over the item
   :return: [changed: bool, value: float]

   Give the preceding item mouse-wheel adjustment of a value: any ``imgui`` slider, drag or input, or a plain
   button or text showing the value. Call it right after the item. Shift steps 0.25x, Ctrl / Cmd 4x::

     imgui.button(f"COM1 {self.com1:.3f} MHz###com1")
     wheeled, com1 = imgee.adjust_item_on_mouse_wheel(self.com1, 118.0, 136.975, 0.025)
     if wheeled:
         self.com1 = round(com1 / 0.025) * 0.025       # stay on the 25 kHz channels

   .. image:: /images/imgee_adjust_mouse_wheel.gif
      :scale: 100%
              
   * **A stable id.** When the item's label shows the value, end it with ``###`` and a fixed id, as above. ImGee keeps
     a wheel gesture with the item that started it; a label that changes (``##`` does not help: the visible text is
     still part of the id) makes a new item each step, and the rest of the gesture is ignored.
   * **Exact steps.** The change is *step* times the wheel's movement, which need not be whole notches (a trackpad,
     a free-spinning wheel), and Shift / Ctrl scale it: round the result if the value must stay on a grid. (Rounding
     to the step also makes Shift's quarter steps round away.)

.. py:function:: adjust_item_on_mouse_wheel_int(v, v_min, v_max, step=1.0, set_cursor=True) -> tuple[bool, int]

   :param int v: Value
   :param int v_min: Minimum
   :param int v_max: Maximum
   :param float step: Change per notch
   :param bool set_cursor: True: show a resize cursor over the item
   :return: [changed: bool, value: int]

   As :func:`adjust_item_on_mouse_wheel`, for an integer item.

.. py:function:: cycle_item_on_mouse_wheel(v, v_min, v_max, ...) -> tuple[bool, int]
                 cycle_item_on_mouse_wheel(v, item_count, ...) -> tuple[bool, int]

   :param int v: Current index
   :param int v_min: Lowest index
   :param int v_max: Highest index
   :param int item_count: Number of choices
   :param bool wrap: True: wrap around at the ends, default False
   :param bool natural_list_order: True: wheel down moves to a higher index, default True
   :param bool consume: True: take the wheel event (the window does not scroll), default True
   :param imgui.MouseCursor\_ hover_cursor: Cursor on hover. Default ``resize_ns``
   :return: [changed: bool, value: int]

   Let the mouse wheel step an index while the preceding item is hovered. Two forms of this function:
   
   .. rst-class:: compact

     * the index ranges over *v_min* to *v_max*, or
     * the index ranges over 0 to *item_count* - 1

   .. code::     

     imgui.button(f"{VIEWS[self.view]}###view")      # a stable id: see adjust_item_on_mouse_wheel
     _, self.view = imgee.cycle_item_on_mouse_wheel(self.view, len(VIEWS))

.. py:function:: toggle_item_on_mouse_wheel(v, wrap=False, only_over_box=True, consume=True, hover_cursor=imgui.MouseCursor_.resize_ns) -> tuple[bool, bool]

   :param bool | int v: Current state
   :param bool wrap: True: wrap around at the ends
   :param bool only_over_box: True: only over the item's box
   :param bool consume: True: take the wheel event (the window does not scroll)
   :param imgui.MouseCursor\_ hover_cursor: Cursor on hover
   :return: [changed: bool, value: bool]

   Let the mouse wheel turn a bool on (up) or off (down) while the preceding item is hovered.


To read the wheel yourself:

.. py:function:: get_mouse_wheel(consume=False) -> float
                 get_mouse_wheel_v(consume=False) -> float
                 get_mouse_wheel_h(consume=False) -> float
                 get_mouse_wheel_either(consume=False) -> float
                 get_mouse_wheel_any(consume=False) -> float

   :param bool consume: True: take the wheel event (the window does not scroll)
   :return: float

   The vertical mouse-wheel movement this frame, in notches (0 if none). It is not limited to the hovered item: test
   :func:`imgui.is_item_hovered` yourself. Returns 0 while the current window can scroll vertically, otherwise returns
   the movement value (see
   :func:`set_mouse_wheel_auto_defeat`). *consume*: clear the movement, so nothing else this frame sees it.

   The wheel functions compared:

   +--------------------------------+----------------------------------+--------------------+------------------+
   | Function                       | Returns                          | 0 while the window | *consume* clears |
   |                                |                                  | scrolls vertically |                  |
   +================================+==================================+====================+==================+
   | ``get_mouse_wheel``            | vertical movement                | yes                | vertical         |
   | ``get_mouse_wheel_v``          |                                  |                    |                  |
   +--------------------------------+----------------------------------+--------------------+------------------+
   | ``get_mouse_wheel_h``          | horizontal movement              | no                 | horizontal       |
   +--------------------------------+----------------------------------+--------------------+------------------+
   | ``get_mouse_wheel_either``     | vertical if non-zero, else       | yes                | both, whichever  |
   | ``get_mouse_wheel_any``        | horizontal                       |                    | is returned      |
   +--------------------------------+----------------------------------+--------------------+------------------+
 

Wheel Behavior (Settings)
+++++++++++++++++++++++++

A turn of the mouse wheel or a trackpad swipe may send many notches. ImGee gives the whole
gesture to the control which took its first notch, so a fast spin never jumps to the next control under the
mouse, and steps choice-type controls (combos, pulldowns) no faster than a minimum interval. These settings apply to
every window. They tune ImGee's own wheel handling (the functions above, the sliders, combos and knobs). They
do not attach to specific widgets.

You probably won't be changing these.

.. py:function:: set_mouse_wheel_auto_defeat(enable=True) -> None
                 get_mouse_wheel_auto_defeat() -> bool

   Get / Set ImGee's control of mouse wheel. When True (the default): in a window which scrolls,
   ImGee's controls leave the mouse wheel to the window. False: the controls always take the wheel while hovered.

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.


Gestures and the choice-control interval:

.. py:function:: clear_wheel_gesture_lock() -> None

   Release the current wheel gesture. While the wheel keeps turning, the control which took the first notch keeps
   it (so a fast spin does not jump to the next control under the mouse); this ends that at once.

.. py:function:: set_wheel_gesture_lock_cooldown(cooldown_sec) -> None

   :param float cooldown_sec: Seconds of wheel silence ending a gesture (0: no lock)

   How long a pause in the wheel ends a gesture (default 0.45 seconds).

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.

.. py:function:: get_wheel_gesture_lock_cooldown() -> float

   :return: float

   The gesture cooldown, in seconds.

.. py:function:: set_discrete_wheel_min_interval(seconds) -> None

   :param float seconds: Minimum seconds between steps (0: off; < 0: automatic)

   Minimum time between steps of choice controls (combos, pulldowns, cyclers), so a trackpad's momentum does not run
   through every choice.

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.

.. py:function:: get_discrete_wheel_min_interval() -> float

   :return: float

   The configured interval (negative: automatic).

.. py:function:: clear_discrete_wheel_ratchet() -> None

   Forget the last step, so the next notch steps at once.


Knobs
-----

Rotary controls: drag up or down, or turn the mouse wheel. A double-click restores the default.

.. rst-class:: compact

* :func:`knob` common widget with optional reset button when *v_default* is specified.
* :func:`knob_percent` simple [0.0, 1.0] knob with percentage display
* :func:`knob_dimmer` simple [low, high] knob with visual OFF detent.
* :func:`knob_ex` to have full control over the knob configuration. 

.. image:: /images/imgee_knobs.png
           :scale: 50%

.. py:function:: knob(label, v, v_min=0.0, v_max=1.0, v_default=None, format="%.2f", radius=0.0, wheel_step=0.0, reset_tooltip=None, flags=KnobFlags_.none) -> tuple[bool, float]

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param float v: Value
   :param float v_min: Minimum value
   :param float v_max: Maximum
   :param float | None v_default: Value the reset button sets (None: no reset button)
   :param str format: printf format of the value, e.g. ``'%.1f ft'``
   :param float radius: Radius in pixels (0: from the font)
   :param float wheel_step: Change per wheel notch (0: ImGee's default)
   :param str | None reset_tooltip: Ignored: ImGee's knob shows no reset tooltip
   :param KnobFlags\_ flags: :class:`KnobFlags_` enumeration
   :return: [changed: bool, value: float]

   A rotary knob: drag up / down, or turn the mouse wheel. Double-click resets it. With *v_default*, a reset button
   follows it, as for :func:`slider`::

     changed, self.gain = imgee.knob("Gain", self.gain, 0.0, 2.0, 1.0, "%.1f")

.. py:function:: knob_percent(label, v, v_min=0.0, v_max=1.0, v_default=1.0, format="%.0f%%", radius=0.0, wheel_step=0.01) -> tuple[bool, float]

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param float v: Value
   :param float v_min: Minimum
   :param float v_max: Maximum
   :param float v_default: Value restored by a double-click
   :param str format: printf format of the value, e.g. ``'%.1f ft'``
   :param float radius: Radius in pixels (0: from the font)
   :param float wheel_step: Change per wheel notch (0: ImGee's default)
   :return: [changed: bool, value: float]

   A knob displaying its value as a percentage.

.. py:function:: knob_dimmer(label, v, v_min=0.05, v_max=1.0, v_default=1.0, v_off=0.0, format="%.0f%%", radius=0.0, wheel_step=0.02, flags=KnobFlags_.none) -> tuple[bool, float]

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param float v: Value
   :param float v_min: Lowest value above the OFF position
   :param float v_max: Maximum
   :param float v_default: Value restored by a double-click
   :param float v_off: Value at the OFF position. None means no off-detent, otherwise v_off must be less than v_min
   :param str format: printf format of the value, e.g. ``'%.1f ft'``
   :param float radius: Radius in pixels (0: from the font)
   :param float wheel_step: Change per wheel notch (0: ImGee's default)
   :param KnobFlags\_ flags: :class:`KnobFlags_` enumeration
   :return: [changed: bool, value: float]

   A dimmer: a knob with a click-stop OFF position below *v_min* (the value then is *v_off*)::

     _, self.panel = imgee.knob_dimmer("Panel", self.panel)

   Note that *v_min* is minimum value above *v_off*.

.. py:function:: knob_ex(label, v, v_min, v_max, v_default=1.0, v_off=None, format="%.2f", radius=0.0, wheel_step=0.0, flags=KnobFlags_.none) -> tuple[bool, float, bool, bool, bool]

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param float v: Value
   :param float v_min: Minimum value
   :param float v_max: Maximum value
   :param float v_default: Value restored by a double-click
   :param float v_off: Value at the OFF position. None means no off-detent, otherwise v_off must be less than v_min
   :param str format: printf format of the value, e.g. ``'%.1f ft'``
   :param float radius: Radius of knob in pixels (0: from the font)
   :param float wheel_step: Change per wheel notch (0: ImGee's default)
   :param KnobFlags\_ flags: :class:`KnobFlags_` enumeration
   :return: [changed: bool, value: float, is_active: bool, is_hovered: bool, is_scrolling: bool]

   The knob with all its options. Also returns whether it is being dragged, is hovered, and/or was turned by the wheel
   this frame.

   Note that *v_min* is minimum value above *v_off*.


Timers and Spinners
-------------------

.. image:: /images/imgee_spinners.gif
   :scale: 100%

.. py:function:: spinner(label, radius=0.0, thickness=-1.0, color=None, speed=1.0) -> bool

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param float radius: Radius in pixels (0: from the font)
   :param float thickness: Line width in pixels (-1: automatic)
   :param Color | None color: :ref:`imgee-color` of line (None: the theme's)
   :param float speed: Rotation speed multiplier
   :return: True if drawn (False while window is collapsed or the widget is out of view.)

   An animated *busy* spinner::

     imgee.spinner("spinner()")

.. py:function:: radial_timer(label, fraction_remaining, radius=0.0, thickness=-1.0, color=None, bg_color=None, clockwise=True) -> bool

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param float fraction_remaining: Fraction of the dial filled, 0.0 to 1.0
   :param float radius: Radius in pixels (0: from the font)
   :param float thickness: Line width in pixels (-1: automatic)
   :param Color | None color: :ref:`imgee-color` of line (None: the theme's)
   :param Color | None bg_color: Background :ref:`imgee-color` (None: the theme's)
   :param bool clockwise: Sweep direction
   :return: True if drawn (False while window is collapsed or the widget is out of view.)

   A dial filled to *fraction_remaining*, sweeping clockwise or counter-clockwise from 12 o'clock (depending on *clockwise* parameter)::

     imgee.radial_timer("radial_timer()", .25, clockwise=False, radius=20, thickness=8, color=(1, 0, 1))

   
.. py:function:: countdown_timer(label, current_sec, max_sec, radius=0.0, thickness=-1.0, color=None, bg_color=None, clockwise=True) -> bool

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param float current_sec: Seconds remaining
   :param float max_sec: Seconds of the full dial
   :param float radius: Radius in pixels (0: from the font)
   :param float thickness: Line width in pixels (-1: automatic)
   :param Color | None color: :ref:`imgee-color` (None: the theme's)
   :param Color | None bg_color: Background :ref:`imgee-color` (None: the theme's)
   :param bool clockwise: Sweep direction
   :return: True if drawn (False while window is collapsed or the widget is out of view.)

   A dial showing *current_sec* of *max_sec* seconds remaining::

     imgee.countdown_timer("countdown_timer()", 33, 100)


.. _imgee-links:

Links, Buttons, Selectables
---------------------------

Links to web pages and documents open through Python's ``webbrowser``, never a shell; see :func:`open_url`.

ImGee's *link* widgets are ``imgui``'s, with a hand cursor: :func:`button`, :func:`small_button`,
:func:`radio_button`, :func:`selectable` and :func:`menu_item` (:func:`imgui.button` and the others are unchanged).
To give any other widget the hand cursor, follow it with :func:`attach_item_cursor`.

.. py:function:: open_url(url) -> bool

   :param str url: Web address or local document path
   :return: bool

   Open a web page in your browser, or a local document (PDF, text, image, ...) in its viewer. Anything else -- another
   kind of address, a program, a folder -- is refused, with a line in XPPython3's log.

   Returns True if opened,  *url* may be absolute file path, http:, https: or file: protocol::

     imgee.open_url("https://xppython3.rtfd.io")
     imgee.open_url("/Users/pbuck/X-Plane/Log.txt")
     imgee.open_url("file:///Users/pbuck/X-Plane/Log.txt")

.. py:function:: text_link(label, url=None, color=None, external=False) -> bool

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param str | None url: Address opened on click (None: nothing is opened)
   :param Color | None color: Link :ref:`imgee-color` (None: the theme's link color)
   :param bool external: True: an external-link icon after the text (clicking it counts too)
   :return: bool, True when link clicked

   A text link, similar to :func:`imgui.text_link`, adding link color, underlined while hovered. When clicked, opens *url* with
   :func:`open_url`; *url* may be a web address or a document::

     imgee.text_link("XPPython3 documentation", "https://xppython3.rtfd.io")
     imgee.text_link("X-Plane Log", "/Users/pbuck/X-Plane/Log.txt", external=True)
     imgee.text_link("X-Plane Log", "file:///Users/pbuck/X-Plane/Log.txt", external=True)
     if imgee.text_link("Show details"):        # no url: just returns True when clicked
         ...

   .. image:: /images/imgee_text_links.png
      :scale: 50%
              
.. py:function:: button(label, size=None) -> LinkClickResult

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :return: :class:`LinkClickResult`

   Same as :func:`imgui.button` with a hand cursor.

.. py:function:: small_button(label) -> LinkClickResult

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :return: :class:`LinkClickResult`

   Same as :func:`imgui.small_button`, but uses hand cursor like :func:`button`.

   .. image:: /images/imgee_buttons.png
      :scale: 50%

.. py:function:: radio_button(label, active) -> bool
                 radio_button(label, v, v_button) -> tuple[bool, int]

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param bool active: This button is selected
   :param int v: Current value of the group
   :param int v_button: This button's value

   Same as :func:`imgui.radio_button` with a hand cursor.

   First form returns ``pressed: bool`` (Not *changed!*) |BR|
   Second form returns ``[pressed: bool, value: int]``

   To detect a change of a group of radio buttons you might::

     old = self.radio
     _, self.radio = imgee.radio_button("First Option", self.radio, 1)
     _, self.radio = imgee.radio_button("Second Option", self.radio, 2)
     _, self.radio = imgee.radio_button("Third Option", self.radio, 3)
     if self.radio != old:
         print("Changed!")

   .. image:: /images/imgee_radio_buttons.png
      :scale: 50%
              
.. py:function:: selectable(label, selected, flags=0, size=None) -> tuple[bool, bool]

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param bool | int selected: Checked state
   :param int flags: ImGui flags of the underlying control :class:`imgui.SelectableFlags_` value
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :return: [clicked: bool, selected: bool]

   Same as :func:`imgui.selectable` with a hand cursor.

   Group these as one-of-n::

      VIEWS = ["First", "Second", "Third", "Fourth"]    

      imgui.text("View (pick one):")
      for i, view in enumerate(VIEWS):
          if imgee.selectable(f"{view}##view", self.selected == i, size=(120, 0))[0]:
              self.selected = i
      imgui.text(f"Showing: {VIEWS[self.selected]}")

   .. image:: /images/imgee_selectable_one.png
      :scale: 50%

   Or as many-of-n::

     for i, view in enumerate(VIEWS):
         clicked, on = imgee.selectable(f"{view}##panel", i in self.shown, size=(120, 0))
         if clicked:
             if on:
                 self.shown.add(i)
             else:
                 self.shown.discard(i)
     imgui.text("Panels: " + (", ".join(VIEWS[i] for i in sorted(self.shown)) or "none"))

   .. image:: /images/imgee_selectable_many.png
      :scale: 50%

.. py:function:: attach_item_cursor(cursor=imgui.MouseCursor_.hand) -> None

   :param imgui.MouseCursor\_ cursor: Cursor over the preceding item.

   Show *cursor* while the preceding item is hovered -- for any widget, e.g. a button which looks like a link::

     if imgui.button("Open Checklist"):
         ...
     imgee.attach_item_cursor()


Pulldowns, Popups and Menus
---------------------------

.. py:function:: select_pulldown(label, current_item, items, tooltips=None, width=0.0, anchor=PopupAnchor.below_item, align=PopupAlign.left, wrap=False, natural_list_order=True) -> tuple[bool, int]

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param int current_item: Selected index
   :param list[str] items: Choices
   :param list[str] | None tooltips: Markdown tooltips, one per choice
   :param float width: Width in pixels (0: automatic)
   :param PopupAnchor anchor: Popup position: :class:`PopupAnchor`
   :param PopupAlign align: Alignment to the item: :class:`PopupAlign`
   :param bool wrap: True: the wheel wraps at the ends
   :param bool natural_list_order: True: wheel down moves to a higher index
   :return: [changed: bool, current_item: int]

   A compact one-line selector. Click it for a list of the choices; closed, it shows the choice and leaves the mouse
   wheel to the window; open, the wheel also steps through the choices::

     changed, self.theme = imgee.select_pulldown("##theme", self.theme, themes.THEME_NAMES, themes.THEME_TIPS, 150.0)

   The list opens below the selector (*anchor* ``PopupAnchor.above_item``: above it, for a selector at the bottom of a
   window). It is not moved to fit the window: leave room for it.

   .. image:: /images/imgee_select_pulldown.gif
      :scale: 100%


Pulldown Settings
+++++++++++++++++

.. py:function:: set_default_pulldown_caret(down_caret, up_caret=None) -> None

   :param str down_caret: Caret when closed (None: ImGee's vector arrow)
   :param str | None up_caret: Caret when open (None: as *down_caret*)

   Text for every pulldown's caret instead of ImGee's vector arrow.

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.

.. py:function:: get_default_pulldown_caret_down() -> str | None

   :return: str | None

   The pulldown caret's text (None: ImGee's arrow).

.. py:function:: get_default_pulldown_caret_up() -> str | None

   :return: str | None

   The open pulldown caret's text (None: ImGee's arrow).

.. py:function:: draw_pulldown_arrow(draw_list, pos, col, dir, font_size, scale=1.0) -> None

   :param ImDrawList draw_list: Draw list (:func:`imgui.get_window_draw_list`)
   :param imgui.ImVec2 pos: Top left corner, in screen pixels
   :param Color col: :ref:`imgee-color`
   :param int dir: Direction, an :class:`imgui.Dir` value
   :param float font_size: Size, as a font size in pixels
   :param float scale: Scale factor

   Draw ImGee's vector arrow into a draw list.


Popups
++++++

Popups consist of two parts: a group of imgui code to be displayed within the popup, and some sort of button or trigger to cause
that group to be displayed.

You'll use a ``with`` context manager to create the :func:`anchored_popup`, the collection of widgets and text to be displayed, and either
:func:`open_popup_at_item` or :func:`open_popup_at_pos` to trigger the popup's display. (Using the context manager
is cleaner, but begin and end functions are also available, see :ref:`begin-and-end-functions`.)      

.. py:function:: anchored_popup(str_id, flags=0, opaque_popup=True, clamp_to_viewport=True)

   :param str str_id: The id given to :func:`open_popup_at_item` or :func:`open_popup_at_pos`
   :param int flags: ImGui window flags (:class:`imgui.WindowFlags_`)
   :param bool opaque_popup: True: a fully opaque background, even with a translucent theme
   :param bool clamp_to_viewport: True: kept on screen -- slid sideways, flipped above or below the item, or scrolled
   :return: a context manager giving True while the popup is open

   Draw a popup opened with :func:`open_popup_at_item` (or :func:`open_popup_at_pos`), placed where that asked::

     # the display trigger
     if imgee.icon_button("##popup_btn", "gear"):
         imgee.open_popup_at_item("##helpful-popup", imgee.PopupAnchor.above_item)
     # the popup
     with imgee.anchored_popup("##helpful-popup") as opened:
         if opened:
             imgui.text("Text to be displayed in popup")
             if imgui.button("Close"):
                 imgui.close_current_popup()

   The same without the context manager, using the :ref:`begin-and-end-functions`::

     if imgee.icon_button("##popup_btn", "gear"):
         imgee.open_popup_at_item("##helpful-popup", imgee.PopupAnchor.above_item)
     if imgee.begin_anchored_popup("##helpful-popup"):
         imgui.text("Text to be displayed in popup")
         if imgui.button("Close"):
             imgui.close_current_popup()
         imgui.end_popup()                       # only when begin_anchored_popup() returned True

   .. image:: /images/imgee_popup.gif
      :scale: 100%

.. py:function:: open_popup_at_item(str_id, anchor=PopupAnchor.auto, align=PopupAlign.auto, popup_flags=0, anchor_gap_y=None) -> bool

   :param str str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :param PopupAnchor anchor: Popup position: :class:`PopupAnchor` (e.g. above or below item, or auto)
   :param PopupAlign align: Alignment to the item: :class:`PopupAlign` (e.g., left, right, center relative the item, or auto)
   :param int popup_flags: ImGui popup flags (:class:`imgui.PopupFlags_`)
   :param float | None anchor_gap_y: Vertical gap in pixels between the item and the popup
      (None: the global default, :func:`get_default_popup_anchor_gap`)
   :return: bool

   Open popup defined by *str_id* (with :func:`anchored_popup`) next to the preceding item.
   Returns True if it opened, False if it was open and now closes.
   Define and draw the popup with :func:`anchored_popup`.

.. py:function:: open_popup_at_pos(str_id, pos, anchor=PopupAnchor.auto, align=PopupAlign.auto, popup_flags=0) -> bool

   :param str str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :param imgui.ImVec2 pos: Screen position, :class:`imgui.ImVec2` or ``(x, y)``
   :param PopupAnchor anchor: Popup position: :class:`PopupAnchor`
   :param PopupAlign align: Alignment to the item: :class:`PopupAlign`
   :param int popup_flags: ImGui popup flags (:class:`imgui.PopupFlags_`)
   :return: bool

   As :func:`open_popup_at_item`, next to a screen position. (Recall imgui position is measured from upper left corner.)

.. py:function:: get_last_popup_size(str_id) -> imgui.ImVec2

   :param str str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :return: :class:`imgui.ImVec2`

   The size of popup *str_id* when it was last drawn.

.. py:function:: get_default_popup_anchor_gap() -> float | None
                 set_default_popup_anchor_gap(gap_y) -> None

   :param float | None gap_y: Vertical gap in pixels between an item and its popup (default None: flush)

   The gap used by every :func:`open_popup_at_item` and menu which isn't given its own. None (the
   default) is *flush*: when the style has both frame and popup borders, the popup moves up by the
   wider of the two so they share one line; otherwise the gap is 0.

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.


Menus
+++++

Both ImGui and ImGee have a set of menu functions. ImGui menus tend to be at the top of the window in a special non-scrolling area, opening downward.
ImGee allows you to place menus anywhere, opening up or down. You may use both mechanisms in the same window, *but you must not intermix
imgui and imgee menu commands*.

For ImGee, you start with a *menu_bar*, which may include any number of *menus* each of which contains some number of *menu_items*.
The *menu_bar* is defined using the :func:`menu_bar` context manager. It will contain one or more :func:`menu` context managers, each
of which contain some number of :func:`menu_item`.


.. py:function:: menu_bar(str_id, config=None, state=None)

   :param str str_id: Unique id
   :param MenuBarConfig | None config: Bar layout (None: the default :class:`MenuBarConfig`)
   :param MenuBarState | None state: State (None: ImGee keeps one per id)
   :return: a context manager (its body always runs)

   A Context Manager for a horizontal bar of menus, each a :func:`menu`. Click a menu to
   open it; while one is open, moving across
   the bar opens the others, and the mouse wheel steps through the open menu's :func:`menu_item` rows::

     with imgee.menu_bar("##view_menus"):
         with imgee.menu("View") as opened:
             if opened:
                 if imgee.menu_item("Cockpit")[0]:
                     ...
                 if imgee.menu_item("Chase")[0]:
                     ...
         with imgee.menu("Tracking") as opened:
             if opened:
                 if imgee.menu_item("Nearest AI")[0]:
                     ...

.. py:function:: menu(label, tooltip_md=None, enabled=True, width=0.0, anchor=None, align=None)

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param str | None tooltip_md: Markdown tooltip of the menu trigger
   :param bool enabled: False: drawn disabled
   :param float width: Width in pixels (0: automatic)
   :param PopupAnchor | None anchor: Popup position: :class:`PopupAnchor` (e.g. above or below item, or auto). None: use the menu bar's
   :param PopupAlign | None align: Alignment: :class:`PopupAlign` (e.g., left, right, center, ...). None: use the menu bar's
   :return: a context manager giving True while this menu is open

   A Context Manager yielding True when opened, containing a number of :func:`menu_item`.
   This *menu* must be contained within a *menu_bar* context in order for the menu to be opened. You should *always*
   check that the *menu* is open (*menu_bars* don't "open")::

     with imgee.menu_bar("##bar"):
         with imgee.menu("Menu 1") as opened:
             if opened:
                 imgee.menu_item(...)
                 imgee.menu_item(...)
                 imgee.menu_item(...)

   The following example shows alternate anchor and alignment for the "Tracking" menu. Note that
   when open, the menu responds to mouse wheel: press :kbd:`Enter` to select item.

   .. code::                 

       with imgee.menu_bar("##view_menus"):
           with imgee.menu("View") as opened:
               if opened:
                   imgee.menu_item("Cockpit", selected=True)
                   imgee.menu_item("Chase")
           with imgee.menu("Tracking", anchor=imgee.PopupAnchor.above_item, align=imgee.PopupAlign.right ) as opened:
               if opened:
                   imgee.menu_item("Nearest AI")


   .. image:: /images/imgee_menus.gif
      :scale: 100%
              
.. py:function:: menu_item(label, shortcut=None, selected=False, enabled=True) -> tuple[LinkClickResult, bool]

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param str | None shortcut: Shortcut text (display only)
   :param bool | int selected: Checked state
   :param bool enabled: False: drawn disabled
   :return: [clicked: LinkClickResult, selected: bool]

   :func:`imgui.menu_item` with a hand cursor, which the mouse wheel can also step through in an open :func:`menu_bar`.
   Note that *selected* represents the state of the menu_item: when the item is clicked, it will toggle its state
   between selected and not-selected. If you don't also *set* the menu_item's *selected* parameter, it will always
   be displayed as non-selected and will always report [clicked, selected=True] when clicked.

.. py:function:: is_menu_bar_open(str_id) -> bool

   :param str str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :return: bool

   True if a menu for this menu_bar *str_id* is open.

.. py:function:: get_menu_bar_last_popup_size(str_id) -> imgui.ImVec2

   :param str str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :return: :class:`imgui.ImVec2`

   The size of menu_bar *str_id*'s open *menu* when it was last drawn.

.. _begin-and-end-functions:

Begin and End Functions
+++++++++++++++++++++++

ImGee's begin and end calls behind :func:`anchored_popup`, :func:`menu_bar` and :func:`menu`, for code
written in the C++ style. Each begin call which returns True must be matched by its end call.

.. py:function:: begin_anchored_popup(str_id, flags=0, opaque_popup=True, clamp_to_viewport=True) -> bool

   :param str str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :param int flags: ImGui flags of the underlying control
   :param bool opaque_popup: True: a fully opaque background, even with a translucent theme
   :param bool clamp_to_viewport: True: kept on screen -- slid sideways, flipped above or below the item, or scrolled
   :return: bool

   Begin a popup opened with :func:`open_popup_at_item`. When True, draw it and call :func:`imgui.end_popup` (:func:`anchored_popup` does both).

.. py:function:: begin_menu_bar(str_id, config=None, state=None) -> bool

   :param str str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :param MenuBarConfig | None config: bar layout (None: the default :class:`MenuBarConfig`)
   :param MenuBarState | None state: State (None: ImGee keeps one per id); must live until :func:`end_menu_bar`
   :return: bool

   Begin a menu bar (as :func:`menu_bar`). Always returns True. You must always call :func:`end_menu_bar`.

.. py:function:: end_menu_bar() -> None

   End :func:`begin_menu_bar`.

.. py:function:: begin_menu(label, tooltip_md=None, enabled=True, width=0.0, anchor=None, align=None) -> bool

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param str | None tooltip_md: Markdown tooltip of the menu trigger
   :param bool enabled: False: drawn disabled
   :param float width: Width in pixels (0: automatic)
   :param PopupAnchor | None anchor: Where this menu opens: a :class:`PopupAnchor` (None: the menu bar's)
   :param PopupAlign | None align: Alignment to its trigger: a :class:`PopupAlign` (None: the menu bar's)
   :return: bool

   Begin a menu (as :func:`menu`) within a menu bar. When True, draw its items. You must call :func:`end_menu`.

.. py:function:: end_menu() -> None

   End :func:`begin_menu`.


Copy Buttons
------------

The copy button copies text to system clipboard. The text to be copied is either:

.. rst-class:: compact

* :func:`copy_button`: Explicitly part of the widget, or
* :func:`copy_last_item_button`: The *immediately* preceding input text field (:func:`imgui.input_text`,
  :func:`imgui.input_text_multiline`, :func:`imgui.input_text_with_hint`).

The copy button will highlight, implying a copy has been made, when text (or fallback_text) is non-empty.
If text is empty, or it cannot locate the *last_item*, it will not highlight.
The button does not actually verify the copy-to-clipboard was successful.

.. image:: /images/imgee_copy_button.gif
   :scale: 100%

.. py:function:: copy_button(label, text_to_copy, duration=1.5, size=None, tooltip=None) -> bool

   :param str label: Button text (text after ``##`` is not shown, as in ImGui); ``"##id"``: *Copy*
   :param str text_to_copy: Text copied on click
   :param float duration: Seconds *Copied!* shows
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :param str | None tooltip: Tooltip (None: ImGee's; ``''``: do not display tooltip)
   :return: bool

   A small button which puts *text_to_copy* on the clipboard and shows *Copied!*. Returns True when clicked.

.. py:function:: copy_last_item_button(label, fallback_text=None, duration=1.5, size=None, tooltip=None) -> bool

   :param str label: As :func:`copy_button`
   :param str | None fallback_text: Text copied when the field is not focused (None: nothing is copied then)
   :param float duration: Seconds *Copied!* shows
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :param str | None tooltip: Tooltip (None: ImGee's; ``''``: do not display tooltip)
   :return: bool

   A copy button for the preceding ``input_text``-type field::

     _, self.code = imgui.input_text("##code", self.code)
     imgui.same_line()
     imgee.copy_last_item_button("##copy_code", self.code)      # (fallback: the field isn't focused)

   Note that adding most any widget other than ``same_line()`` or a tooltip
   between the ``input_text()`` and ``copy_last_item_button()`` will cause this function to fail to find
   the correct field and the *fallback_text* will be copied. Similarly, the ``input_text()`` field, must
   be the field losing focus (e.g., recently edited). If you've not clicked on the input field, nothing will
   get copied (unless *fallback_text* is provided).

File Dialogs
------------

Non-blocking: the dialog is drawn in your window, frame after frame, until the user picks a file or cancels.
Note that *we* don't actually load a file or save it: these are just "file pickers".

.. py:function:: open_file_dialog(title, is_open, starting_dir=".", extensions=None, confirm_label="Open", restrict_to_starting_dir=False) -> tuple[bool, str | None]

   :param str title: Dialog title
   :param bool | int is_open: Show the dialog
   :param str starting_dir: Starting folder
   :param str | Sequence[str] | None extensions: File types, e.g. ``'.py'``, ``('.json', '.ini')`` or ``'.json;.ini'`` (None: all)
   :param str confirm_label: Confirm button label (empty: ``Open``)
   :param bool restrict_to_starting_dir: True: the user cannot leave *starting_dir* and its subfolders
   :return: [is_open: bool, filepath: str | None]

   A file chooser in the current window. Call it every frame with your *is_open* flag, and keep the returned one:

   
   .. rst-class:: compact

   * not open: ``(False, None)`` (nothing is drawn)
   * still open: ``(True, None)``
   * a file picked: ``(False, path)``
   * canceled or closed: ``(False, None)``

   ::

     if imgui.button("Open..."):
         self.open_dialog = True
     self.open_dialog, path = imgee.open_file_dialog("Open", self.open_dialog, start_dir, ".py")
     if path is not None:
         self.load(path)

   .. image:: /images/imgee_open_file.gif
      :scale: 100%

.. py:function:: save_file_dialog(title, is_open, starting_dir=".", default_filename="", extensions=None, confirm_label="Save", restrict_to_starting_dir=False) -> tuple[bool, str | None]

   :param str title: Dialog title
   :param bool | int is_open: Show the dialog
   :param str starting_dir: Starting folder
   :param str default_filename: File name offered
   :param str | Sequence[str] | None extensions: File types, e.g. ``'.py'``, ``('.json', '.ini')`` or ``'.json;.ini'`` (None: all)
   :param str confirm_label: Confirm button label (empty: ``Save``)
   :param bool restrict_to_starting_dir: True: the user cannot leave *starting_dir* and its subfolders
   :return: [is_open: bool, filepath: str | None]

   As :func:`open_file_dialog`, choosing a file name to save to. The only differences are the *default_filename* and the different default *confirm_label*.

.. py:function:: file_picker_combo(label, current_file, directory, extensions=None, flags=0) -> tuple[bool, str]

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param str current_file: Selected file (``''``: none)
   :param str directory: Folder whose files are listed
   :param str | Sequence[str] | None extensions: File types, e.g. ``'.py'``, ``('.json', '.ini')`` or ``'.json;.ini'`` (None: all)
   :param int flags: :class:`imgui.ComboFlags_` enumeration
   :return: [changed: bool, current_file: str]

   A combo box of the files in *directory*. (You cannot traverse directories.)::

     changed, self.selected_file = imgee.file_picker_combo("##label", self.selected_file,
         directory=xp.INTERNALPLUGINSPATH, extensions=['py'])

   .. image:: /images/imgee_file_picker.gif
      :scale: 100%


Types
-----

.. py:class:: PopupAnchor

   Where an anchored popup opens, relative to its item.

   .. py:attribute:: below_item
      :value: 0

   .. py:attribute:: above_item
      :value: 1

   .. py:attribute:: auto
      :value: 2


.. py:class:: PopupAlign

   How an anchored popup is aligned with its item.

   .. py:attribute:: left
      :value: 0

   .. py:attribute:: right
      :value: 1

   .. py:attribute:: center
      :value: 2

   .. py:attribute:: auto
      :value: 3


.. py:class:: KnobFlags_

   Flags for the knobs (combine with ``|``).

   .. py:attribute:: none
      :value: 0

   .. py:attribute:: no_input
      :value: 1

   .. py:attribute:: no_detent
      :value: 2

   .. py:attribute:: show_ticks
      :value: 4

   .. py:attribute:: value_below
      :value: 8

   .. py:attribute:: no_value_text
      :value: 16

   .. py:attribute:: cursor_hand
      :value: 32


.. py:class:: ComboArrowStyle

   How wheel combos draw their arrow (:func:`set_default_combo_arrow_style`).

   .. py:attribute:: down_when_closed
      :value: 0

   .. py:attribute:: standard
      :value: 0

   .. py:attribute:: right_when_closed
      :value: 1

   .. py:attribute:: up_when_closed
      :value: 2

   .. py:attribute:: static_down
      :value: 3


.. py:class:: MenuBarConfig()

   Layout of a menu bar (:func:`begin_menu_bar`).

   .. py:attribute:: anchor
      :type: PopupAnchor

   .. py:attribute:: align
      :type: PopupAlign

   .. py:attribute:: auto_same_line
      :type: bool

   .. py:attribute:: item_spacing_x
      :type: float

   .. py:attribute:: show_caret
      :type: bool

   .. py:attribute:: flip_caret_on_open
      :type: bool

   .. py:attribute:: match_trigger_width
      :type: bool

   .. py:attribute:: dynamic_cursors
      :type: bool

   .. py:attribute:: popup_flags
      :type: int

   .. py:attribute:: anchor_gap_y
      :type: float | None

      Vertical gap in pixels between a menu and its popup (default None: the global default,
      :func:`get_default_popup_anchor_gap`).

   .. py:attribute:: opaque_popup
      :type: bool

      True (the default): menus have a fully opaque background, even with a translucent theme.

   .. py:attribute:: clamp_to_viewport
      :type: bool

      True (the default): menus are kept on screen -- slid sideways, flipped above or below, or scrolled.


.. py:class:: MenuBarState()

   The state of a menu bar; optional (:func:`begin_menu_bar` keeps one per id otherwise).

   .. py:attribute:: is_latched
      :type: bool

   .. py:attribute:: active_menu_id
      :type: int

   .. py:attribute:: active_menu_index
      :type: int

   .. py:attribute:: last_popup_size
      :type: imgui.ImVec2


.. py:class:: LinkClickResult

   Short answer: like typical *changed* parameter returned by widgets, you can
   test :class:`LinkClickResult` the same way for truthiness as in ``if imgee.button("..."):``. In general
   you probably don't care.

   What :func:`button`, :func:`small_button`, :func:`menu_item` and the Markdown text links return, as ImGee
   does in C++. You can test it (i.e., ``if``, ``bool()``, ``not``, ``and``) for whether the widget was clicked; testing it
   also marks the click as handled. A result *never tested* leaves the click to a following timed tooltip,
   which then shows at once, and hides on the next click::

     imgee.button("Engine")                     # button result not tested: a click shows the tooltip at once
     imgee.timed_tooltip.text("N1 92%, EGT 640")

     if imgee.button("Save"):                   # button result tested: the click is yours; the tooltip waits for hover
         ...
     imgee.timed_tooltip.text("Save the flight plan")

   Keeping the result for later (``clicked = imgee.button(...)``) does not test it: use
   ``bool(imgee.button(...))`` to keep the click alone. A LinkClickResult *is not* a ``bool``, so ``imgee.button(...) == True`` is
   always False.

   .. py:attribute:: clicked
      :type: bool

      Whether the widget was clicked, without marking the click as handled.

   The difference is easiest to see with a click-only tooltip (``TooltipConfig.hover_delay_cycles = -1``): the
   untested button shows it on a click; the tested one never does. With hover enabled, the tooltip usually
   appears from hovering before the click, in both.

