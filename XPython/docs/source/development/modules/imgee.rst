ImGee
=====

.. py:module:: imgee

`ImGee <https://github.com/slgoldberg/ImGee>`_ is a toolkit of extensions, widgets and themes for Dear ImGui.

ImGee comes as the ``imgee`` package, which XPPython3 installs for you (with the ``imgui-bundle`` package it
draws with), so it is available to any :class:`xp_imgui.Window` (using ``binding="bundle"``)
or :class:`xp_imgui.AvionicsDevice`. ImGee is not available with the older ``pyimgui`` binding.

To use, import ImGui and ImGee::

  from XPPython3 import xp_imgui
  from imgui_bundle import imgui
  import imgee

and call ImGee from your window's draw callback, exactly as you call ``imgui``::

  >>> def draw(windowID, refCon):
  ...     imgui.text("Panel lights")
  ...     changed, refCon['lights'] = imgee.knob_percent("##lights", refCon['lights'])
  ...     imgee.timed_tooltip.text_md("Panel flood lights: **0%** to **100%**")
  ...
  >>> win = xp_imgui.Window(draw=draw, refCon={'lights': 0.5}, binding="bundle", visible=1)

ImGee keeps some state for each window (each ImGui context). It is released automatically when the window is
deleted, so there is nothing for your plugin to clean up.

.. tip:: To see examples live, with their code, run the :doc:`gallery <imgee_demo>`, or paste
         ImGee code into the :doc:`ImGui Canvas </development/devel_canvas>`, which imports ``imgee`` for you.

The following documentation pages follow ImGee's headers:

* :doc:`imgee_themes`: Curated color themes (Charcoal, Rusty, Paper Light), and a theme shared by several windows.

* :doc:`imgee_widgets`: Toggle switches, sliders and drags with a reset button, knobs, mouse-wheel helpers,
  spinners and countdown dials, links, popups and menu strips, copy buttons and file dialogs.

* :doc:`imgee_badges`: Badges, pills and keyboard key caps.

* :doc:`imgee_icons`: Procedural vector icons, and buttons which use them.

* :doc:`imgee_images`: Your own images, for use in Markdown, badges and pills, or by themselves.

* :doc:`imgee_tooltip`: Stationary, timed tooltips with plain or Markdown text (``imgee.timed_tooltip``).

* :doc:`imgee_markdown`: Render Markdown -- tables, callouts, images, custom tags -- in an ImGui window
  (``imgee.markdown``).

* :doc:`imgee_typography`: Font roles (title, small, monospace, ...) and inline styled text.

* :doc:`imgee_viewer`: A zoomable viewport, and a complete Markdown document viewer.

* :doc:`imgee_demo`: A gallery of live examples, with their Python code.

.. _imgee-conventions:

Conventions
-----------

**Value widgets return a tuple** ``(changed, value)``
+++++++++++++++++++++++++++++++++++++++++++++++++++++

  Similar to other ``imgui`` functions, we pass, and return, the current value of the widget::

    changed, self.gain = imgee.knob("Gain", self.gain)

  Where C++ returns more parameters, an ``_ex`` function returns the extras and the plain one does not: :func:`knob_ex`,
  :func:`toggle_buttons_ex`.


**Reset buttons**
+++++++++++++++++

  Controls given a *v_default* (:func:`slider`, :func:`combo`, :func:`knob`, ...) show a reset button, which also
  restore a previous value: clicking reset sets the default, and clicking again returns to the previous value.
  ImGee remembers that value for you, per window title and label, until X-Plane quits::

    changed, self.trim = imgee.slider("Trim", self.trim, -1.0, 1.0, v_default=0.0)

.. _imgee-color:

**Color**
+++++++++

  Colors can be specific any of multiple ways

  * :class:`imgui.ImVec4`,
  * a tuple ``(r, g, b)`` or ``(r, g, b, a)`` of floats in the range [0..1],
  * or a packed ``int`` as returned by :func:`imgui.get_color_u32` or :func:`xp.makeColor`.

  Where a color is optional, None usually means use the theme's.

**Sizes and positions**
+++++++++++++++++++++++

  May be an :class:`imgui.ImVec2` or a ``(x, y)`` tuple. A size defaults to None: the widget decides
  (from its text or font, the space available, or an image's own size). 0 on one axis leaves just that
  axis to the widget.

**Ids**
+++++++

  May be a ``str`` (hashed in the current ImGui window, as :func:`imgui.push_id` does) and, where listed as
  ``str | int``, an ``int`` ImGuiID such as :func:`imgui.get_id("...")<imgui.get_id>` returns.

  An ImGee widget's *label* is also its id, as in ImGui: ``"Gain##left"`` shows ``Gain`` with id ``Gain##left``
  (two widgets can share a visible label); ``"{v:.1f} dB###gain"`` shows the value with id ``gain`` only.
  Use ``###`` whenever a label shows a changing value: ImGee remembers state by id -- a mouse-wheel gesture,
  a reset button's restore value, a pinned tooltip -- and a changing id loses it (``##`` does not help: the
  visible text is still part of the id).

**Text**
++++++++

  Where C++ takes printf-style arguments, Python takes the finished ``str`` (use an f-string). A
  widget's *format* is used to alter its display based on the widget's value.
  For example, :func:`slider(..., format="%.1f ft")<slider>` would display its value as "1.1 ft", "3.0 ft", etc.

**Tooltips and similar**
++++++++++++++++++++++++
  "For the preceding item" functions attach to the ImGui item drawn just before them, as
  :func:`imgui.is_item_hovered` does.

**Mouse wheel**
+++++++++++++++

  Most ImGee controls also respond to the mouse wheel while hovered. Hold :kbd:`Shift`
  (or :kbd:`Option`) for fine steps, :kbd:`Ctrl` (or :kbd:`Cmd`) for coarse steps. Inside a window which
  scrolls, the wheel scrolls the widget instead (see :func:`set_mouse_wheel_auto_defeat`) when hovered.

**Settings are global**
+++++++++++++++++++++++

  Some *settings* functions affect every window of *every plugin*, as in C++.

  .. caution:: Refrain from using these global settings: a change made by one plugin alters the behavior of
     every other plugin's windows. Use per-widget settings where possible. The global settings are the
     ``set_default_...`` functions, :func:`set_dynamic_cursors_enabled`, :func:`set_reset_button_undo_enabled`,
     :func:`set_mouse_wheel_auto_defeat`, :func:`set_wheel_gesture_lock_cooldown` and
     :func:`set_discrete_wheel_min_interval`.

**Structs**
+++++++++++

  Such as :class:`DocumentViewerConfig` are created empty and set field by field, as in C++.

Package Members
---------------

.. py:data:: IMGEE_VERSION
   :type: str

   The version of ImGee in the ``imgee`` package, for example ``"1.7.1"``.

.. py:data:: IMGEE_VERSION_NUM
   :type: int

   The same version as a number, for comparisons.

.. py:function:: set_dynamic_cursors_enabled(enabled=True) -> None

   :param bool enabled: True: ImGee widgets set hover cursors

   ImGee widgets change the mouse cursor while hovered -- a hand over links and buttons, a resize arrow over knobs
   and sliders. This turns that on or off for *every* window: it is one global switch, not per window.

   (A window shows these cursors only while its own cursor handling is on; see :meth:`xp_imgui.Window.setCursorHandling`.)

   .. caution:: A global setting: a change made by one plugin alters the behavior of every other plugin's
      windows. Refrain from using it; use per-widget settings where possible.

.. py:function:: get_dynamic_cursors_enabled() -> bool

   :return: bool

   Whether ImGee widgets set their hover cursors (see :func:`set_dynamic_cursors_enabled`).


.. py:function:: live_contexts() -> int

   :return: The number of ImGui contexts (windows) for which ImGee currently holds state.

   Useful for checking that windows release their ImGee state when deleted.

Internal
--------

XPPython3 itself uses these functions; plugins should not. ImGee asks them about *the window being drawn*, and
XPPython3 answers for each of its windows -- every plugin's -- so that ImGee widgets behave well in VR and while a
window is moved:

.. rst-class:: compact

* **VR laser wand**: X-Plane reports a laser wand's position only while it points at a window, and not at all
  between clicks, so it cannot hover. In VR with the wand (not X-Plane's VR 3D mouse cursor), a tooltip opened by a
  click stays open after the click, and choice controls (combos, pulldowns, cyclers) step at most every 0.4 seconds,
  since a thumbstick repeats quickly.
* **Window moves**: X-Plane moves a window with the mouse, so the mouse does not move over the widget beneath it. While
  a window's position or size changes, tooltips close and none opens.

.. caution:: XPPython3 sets these callbacks itself, for every window. A plugin which sets its own replaces
   XPPython3's for all plugins' windows: leave them alone.

.. py:function:: get_discrete_wheel_min_interval_callback() -> Callable[[], float] | None
                 set_discrete_wheel_min_interval_callback(fn) -> None

   :param Callable[[], float] | None fn: Called with no arguments; returns the interval in seconds (None: no callback)

   The *automatic* interval: while :func:`set_discrete_wheel_min_interval` is negative (the default), choice
   controls ask *fn* for the window being drawn -- for example 0.4 seconds for a VR laser wand, whose thumbstick
   repeats quickly, and 0 otherwise. With no callback, automatic is 0 (off). An exception raised by *fn* is logged and
   counts as 0.

.. py:currentmodule:: imgee.timed_tooltip

.. py:function:: get_host_hoverless_pointer_callback() -> Callable[[], bool] | None
                 set_host_hoverless_pointer_callback(fn) -> None

   :param Callable[[], bool] | None fn: Called with no arguments; returns True while the pointer cannot hover (None: no callback)

   For pointers which only touch a window while clicking, such as a VR laser wand. When ImGui loses the
   cursor after a click, a tooltip opened by clicking stays open if *fn* returns True, and closes normally if it
   returns False (a desktop mouse). With no callback, it stays open. An exception raised by *fn* is logged and
   counts as False.

.. py:function:: is_host_hoverless_pointer() -> bool

   :return: bool

   True when a callback is set and returns True.

.. py:function:: get_host_window_moving_callback() -> Callable[[], bool] | None
                 set_host_window_moving_callback(fn) -> None

   :param Callable[[], bool] | None fn: Called with no arguments; returns True while the window being drawn is moved or resized (None: no callback)

   While *fn* returns True, any tooltip shown closes and none opens -- the mouse may not move relative to the
   window while it is dragged, so the tooltips cannot tell by themselves. An exception raised by *fn* is logged and
   counts as False.

.. py:function:: is_host_window_moving() -> bool

   :return: bool

   True when a callback is set and returns True.

.. py:currentmodule:: imgee


.. toctree::
   :hidden:

   /development/modules/imgee_themes
   /development/modules/imgee_widgets
   /development/modules/imgee_badges
   /development/modules/imgee_icons
   /development/modules/imgee_images
   /development/modules/imgee_tooltip
   /development/modules/imgee_markdown
   /development/modules/imgee_markdown_examples
   /development/modules/imgee_typography
   /development/modules/imgee_viewer
   /development/modules/imgee_demo
