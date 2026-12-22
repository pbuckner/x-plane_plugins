ImGee Demo
==========

.. py:currentmodule:: imgee

To use::

  import imgee

ImGee's interactive showcase: every ImGee feature, in tabs, as ``imgui.show_demo_window()`` is for ImGui. Draw it
in an xp_imgui window to explore ImGee.

.. py:function:: show_imgee_demo_content(str_id="##ImGeeDemo", host_supports_transparency=True) -> None

   :param str str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :param bool host_supports_transparency: False: an opaque backdrop (e.g. a popped-out window)

   ImGee's showcase -- every feature, in tabs -- drawn in the current window (as ``imgui.show_demo_window`` shows
   ImGui's)::

     def draw(windowID, refCon):
         imgee.show_imgee_demo_content()

.. py:function:: show_imgee_demo_window(p_open=None) -> bool | None

   :param bool | int | None p_open: None: no close box; bool: a close box (keep the returned value)
   :return: bool | None

   The showcase in its own ImGui window inside the current one.

.. py:function:: set_imgee_demo_tab(index) -> None

   :param int index: Tab, 0 to 7

   Select a tab of the next showcase drawn (once: the user can still click tabs).

.. py:function:: set_imgee_demo_theme(theme_index) -> None

   :param int theme_index: 0 Charcoal, 1 Rusty, 2 ImGui Dark, 3 ImGui Classic, 4 Paper Light

   Apply a theme with the next showcase drawn (once). It sets the window's ImGui style.

.. py:function:: set_imgee_demo_zoom(zoom) -> None

   :param float zoom: Content zoom, 0.75 to 2.0

   Set the showcase's content zoom, from its next frame.

.. py:function:: toggle_reset_imgee_demo_zoom() -> None

   Toggle the showcase's zoom between 100% and the last zoom.

.. py:function:: get_imgee_demo_zoom() -> float

   :return: float

   The showcase's content zoom.

