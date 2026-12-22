ImGee Icons
===========

.. py:currentmodule:: imgee

To use::

  import imgee

ImGee draws its icons as vector shapes: they need no icon font, and stay sharp at any
size. Names are forgiving -- ``"undo"``, ``"ICON_FA_UNDO"``, ``":undo:"`` and ``"↺"`` are the same icon::

  if imgee.icon_button("##settings", "gear", tooltip="Settings"):
      self.show_settings = True
  imgee.button_icon("Open", "folder-open")

Icons are also available inline in Markdown and styled text: ``<icon gear />``, ``:check:``.

.. py:function:: icon(name, size=0.0, color=None) -> None

   :param str name: Icon name, in any accepted spelling
   :param float size: Size in pixels (0: the font size)
   :param Color | None color: Color (None: the text color)

   Draw an icon as an ImGui item, at the cursor, like ``imgui.text()``.

.. py:function:: icon_button(str_id, icon_name, size=None, tooltip=None, icon_color=None) -> bool

   :param str str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :param str icon_name: Icon name
   :param ImVec2 | None size: Size in pixels, ``ImVec2`` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :param str | None tooltip: Tooltip (None: ImGee's; ``''``: none)
   :param Color | None icon_color: Icon color (None: the text color)
   :return: bool

   A square button showing only an icon. Returns True when clicked.

.. py:function:: button_icon(label, icon_name, size=None, icon_on_right=False, tooltip=None, icon_color=None) -> bool

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param str icon_name: Icon name
   :param ImVec2 | None size: Size in pixels, ``ImVec2`` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :param bool icon_on_right: True: the icon after the text
   :param str | None tooltip: Tooltip (None: ImGee's; ``''``: none)
   :param Color | None icon_color: Icon color (None: the text color)
   :return: bool

   A button with an icon and text. Returns True when clicked.

.. py:function:: draw_vector_icon(draw_list, pos, size, col, name) -> bool

   :param ImDrawList draw_list: Draw list (``imgui.get_window_draw_list()``)
   :param ImVec2 pos: Screen position in pixels, ``ImVec2`` or ``(x, y)``
   :param float size: Height in pixels
   :param Color col: Color
   :param str name: Icon name, in any accepted spelling
   :return: bool

   Draw an icon into a draw list, at *pos*. Returns False if *name* is not an icon.

.. py:function:: is_vector_icon(name) -> bool

   :param str name: Icon name, in any accepted spelling
   :return: bool

   True if *name* (in any accepted spelling) is one of ImGee's vector icons.

