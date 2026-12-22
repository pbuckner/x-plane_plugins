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

.. tip:: To see every feature live, call :func:`show_imgee_demo_content` in a window, or paste
         ImGee code into the :doc:`ImGui Canvas </development/devel_canvas>`, which imports ``imgee`` for you.

Names
-----

ImGee is C++: its functions are in Dear ImGui's ``ImGui::`` namespace. XPPython3's bindings are made from ImGee's
headers, and follow them closely:

* **One module**, as in C++: ``ImGui::Knob`` is ``imgee.knob``. ImGee's two sub-namespaces are sub-modules:
  ``ImGui::TimedTooltip::Text`` is ``imgee.timed_tooltip.text``, ``ImGui::Markdown::Text`` is
  ``imgee.markdown.text`` (also ``imgee.md.text``, as C++'s ``ImGui::MD``).

* **snake_case names**: ``ToggleButton`` is ``toggle_button``, ``TextMDLink`` is ``text_md_link``,
  ``OpenURL`` is ``open_url``. Parameters too: ``imageName`` is ``image_name``. Arguments are in C++'s order.

* **Every C++ alias** is there too: ``activity_spinner`` is ``spinner``, ``text_markdown`` is ``text_md`` -- except
  for the merged controls below.

* **Merged controls**: a mouse-wheel slider, drag, combo or knob and its C++ ``...WithReset`` twin are one function,
  :func:`slider`, :func:`slider_int`, :func:`slider_percent`, :func:`drag`, :func:`drag_int`, :func:`combo` and
  :func:`knob`: give *v_default* (*default_item*) for the reset button, leave it None for none.

* **float and int**: where C++ overloads a widget for ``float`` and ``int`` values, Python has two names, as
  ``imgui.slider_float`` and ``imgui.slider_int`` do: :func:`slider` and :func:`slider_int`.
  A ``bool`` value takes an ``int`` too, by its truth: :func:`toggle_button` has no ``_int`` twin.

* **Sizes** default to ``None``: the widget decides, from its text or font, the space available, or an image's own
  size. Pass ``(w, h)`` to choose; 0 on one axis leaves just that axis to the widget, as in C++.

* **Other overloads** keep the one name, and are chosen by the arguments' types, as listed for each function: for
  example :func:`badge` takes a :class:`BadgeVariant` or a color.

The pages follow ImGee's headers:

* :doc:`imgee_themes`: Curated color themes (Charcoal, Rusty, Paper Light), and a theme shared by several windows.

* :doc:`imgee_widgets`: Toggle switches, sliders and drags with a reset button, knobs, mouse-wheel helpers,
  spinners and countdown dials, links, popups and menu strips, copy buttons and file dialogs.

* :doc:`imgee_badges`: Badges, pills, tags and keyboard key caps.

* :doc:`imgee_icons`: Procedural vector icons, and buttons which use them.

* :doc:`imgee_tooltip`: Stationary, timed tooltips with plain or Markdown text (``imgee.timed_tooltip``).

* :doc:`imgee_markdown`: Render Markdown -- tables, callouts, images, custom tags -- in an ImGui window
  (``imgee.markdown``), and images.

* :doc:`imgee_typography`: Font roles (title, small, monospace, ...) and inline styled text.

* :doc:`imgee_viewer`: A zoomable viewport, and a complete Markdown document viewer.

* :doc:`imgee_demo`: ImGee's interactive showcase.

.. _imgee-conventions:

Conventions
-----------

**Value widgets return a tuple** ``(changed, value)``
+++++++++++++++++++++++++++++++++++++++++++++++++++++

  As XPPython3's ``imgui`` does: pass in the current value,
  and keep the returned one::

    changed, self.gain = imgee.knob("Gain", self.gain)

  Where C++ reports more, an ``_ex`` function returns the extras and the plain one does not: :func:`knob_ex`,
  :func:`toggle_buttons_ex`.


**Reset buttons**
+++++++++++++++++

  Controls given a *v_default* (:func:`slider`, :func:`combo`, :func:`knob`, ...) show a reset button, which also
  restores: clicking reset sets the default, and clicking again goes back to the previous value. One-click A/B
  comparison. ImGee remembers that value for you, per window title and label, until X-Plane quits.

  .. code::

     changed, self.trim = imgee.slider("Trim", self.trim, -1.0, 1.0, v_default=0.0)

.. _imgee-color:

**Color**
+++++++++

  May be an ``imgui.ImVec4``, a tuple ``(r, g, b)`` or ``(r, g, b, a)`` of floats in the range
  [0..1], or a packed ``int`` as returned by ``imgui.get_color_u32()`` or ``xp.makeColor()``. Where a color is
  optional, None means the theme's.

**Sizes and positions**
+++++++++++++++++++++++

  May be an ``imgui.ImVec2`` or a ``(x, y)`` tuple. A size defaults to None: the widget decides
  (from its text or font, the space available, or an image's own size). 0 on one axis leaves just that
  axis to the widget.

**Ids**
+++++++

  May be a ``str`` (hashed in the current ImGui window, as ``imgui.push_id`` does) and, where listed as
  ``str | int``, an ``int`` ImGuiID such as ``imgui.get_id("...")`` returns.

  A widget's *label* is also its id, as in ImGui: ``"Gain##left"`` shows ``Gain`` with id ``Gain##left``
  (two widgets can share a visible label); ``"{v:.1f} dB###gain"`` shows the value with id ``gain`` only.
  Use ``###`` whenever a label shows a changing value: ImGee remembers state by id -- a mouse-wheel gesture,
  a reset button's restore value, a pinned tooltip -- and a changing id loses it (``##`` does not help: the
  visible text is still part of the id).

**Text**
++++++++

  Where C++ takes printf-style arguments, Python takes the finished ``str`` (use an f-string). A
  widget's *format* -- how a slider displays its value, e.g. ``"%.1f ft"`` -- is passed to ImGui as is.

**Tooltips and similar**
++++++++++++++++++++++++
  "For the preceding item" functions attach to the ImGui item drawn just before them, as
  ``imgui.is_item_hovered()`` does.

**Mouse wheel**
+++++++++++++++

  Most ImGee controls also respond to the mouse wheel while hovered. Hold :kbd:`Shift`
  (or :kbd:`Option`) for fine steps, :kbd:`Ctrl` (or :kbd:`Cmd`) for coarse steps. Inside a window which
  scrolls, the wheel scrolls instead (see :func:`set_mouse_wheel_auto_defeat`).

**Settings are global**
+++++++++++++++++++++++

  Functions named ``set_default_...`` (and :func:`set_dynamic_cursors_enabled`) affect
  every window of every plugin, as in C++.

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

.. py:function:: get_dynamic_cursors_enabled() -> bool

   :return: bool

   Whether ImGee widgets set their hover cursors (see :func:`set_dynamic_cursors_enabled`).


.. py:function:: live_contexts() -> int

   :return: The number of ImGui contexts (windows) for which ImGee currently holds state.

   Useful for checking that windows release their ImGee state when deleted.

.. toctree::
   :hidden:

   /development/modules/imgee_themes
   /development/modules/imgee_widgets
   /development/modules/imgee_badges
   /development/modules/imgee_icons
   /development/modules/imgee_tooltip
   /development/modules/imgee_markdown
   /development/modules/imgee_typography
   /development/modules/imgee_viewer
   /development/modules/imgee_demo
