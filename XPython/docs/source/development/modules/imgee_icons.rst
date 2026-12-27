ImGee Icons
===========

.. py:currentmodule:: imgee

To use::

  import imgee

ImGee draws its icons as vector shapes: they need no icon font, and stay sharp at any
size. Names are forgiving -- ``"undo"``, ``"ICON_FA_UNDO"``, ``":undo:"`` and ``"↺"`` are the same icon::

  if imgee.icon_button("##settings", "gear", tooltip="Settings"):
      self.show_settings = True
  imgee.icon_button("Open", "external-link")

Vector Icons are also available inline in Markdown and styled text: ``<icon gear />``.

To show images of your own, see :doc:`imgee_images`.

.. py:function:: icon(name, size=0.0, color=None) -> None

   :param str name: Icon name, in any accepted spelling (:func:`vector_icon_names`)
   :param float size: Size in pixels (0: the font size)
   :param Color | None color: Color (None: the text color)

   Draw an icon at the cursor. Compare :func:`icon` and :func:`icon_button`, the latter draws the icon within a button::

     imgee.icon("gear")
     imgee.icon_button("gear")

   .. image:: /images/imgee_icon.png
              :scale: 50%

.. py:function:: icon_button(label, icon_name, size=None, icon_on_right=False, tooltip=None, icon_color=None) -> bool

   :param str label: Text shown beside the icon (text after ``##`` is not shown, as in ImGui); ``"##id"``: the icon only
   :param str icon_name: Icon name (:func:`vector_icon_names`)
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :param bool icon_on_right: True: the icon after the text
   :param str | None tooltip: Tooltip (None: ImGee's; ``''``: none)
   :param Color | None icon_color: Icon color (None: the text color)
   :return: bool

   A button with an icon and text or, when the label is only ``##id``, a square button showing just the icon (which
   grows with *size*). Returns True when clicked::

     imgee.icon_button("##settings", "gear", tooltip="Settings")      # icon only
     imgee.icon_button("Undo", "undo")                                # icon, then text
     imgee.icon_button("Next", "caret-right", icon_on_right=True)     # text, then icon

   .. image:: /images/imgee_icon_button.png
              :scale: 50%
                      
.. py:function:: draw_vector_icon(draw_list, pos, size, col, name) -> bool

   :param ImDrawList draw_list: Draw list (``imgui.get_window_draw_list()``)
   :param imgui.ImVec2 pos: Screen position in pixels, :class:`imgui.ImVec2` or ``(x, y)``
   :param float size: Height in pixels
   :param Color col: Color
   :param str name: Icon name, in any accepted spelling (:func:`vector_icon_names`)
   :return: bool

   Draw a vector icon *into* a draw list, at *pos*. Returns False if *name* is not an icon (see :func:`vector_icon_names`.)

.. py:function:: is_vector_icon(name) -> bool

   :param str name: Icon name, in any accepted spelling (:func:`vector_icon_names`)
   :return: bool

   True if *name* (in any accepted spelling) is one of ImGee's vector icons.

.. py:function:: vector_icon_names() -> list[str]

   :return: The names of ImGee's vector icons, in canonical spelling, e.g. ``['undo', 'redo', 'external-link', ...]``

   Every vector icon known by ImGee. :func:`is_vector_icon` also accepts other spellings of these names (``'cog'``,
   ``'fa-gear'``, ``'⚙'``), which this list does not include. For example, to show them all::

     for name in imgee.vector_icon_names():
         imgee.icon(name)
         imgui.same_line()
         imgui.text(name)

   .. image:: /images/imgee_named_icons.png
              :scale: 50%


Font Awesome Icons
------------------

Besides ImGee's vector icons, XPPython3 :class:`xp_imgui.Windows <xp_imgui.Window>` can draw any of over 1,000 icons of
`Font Awesome 6 <https://fontawesome.com/v6/search?f=classic&s=solid&ic=free-collection>`_ (Free, Solid),
which imgui-bundle includes. They are
characters of a font, merged into the window's fonts (its default font and the bold, italic and code fonts), so they
work anywhere text does -- ``imgui.text()``, buttons, Markdown, badges and styled text -- and stay sharp at any size.
Use the names in imgui-bundle's ``icons_fontawesome_6`` module::

  from imgui_bundle import imgui, icons_fontawesome_6 as fa

  imgui.text(f"{fa.ICON_FA_GAS_PUMP} Fuel")
  if imgui.button(f"{fa.ICON_FA_FLOPPY_DISK} Save"):
      ...
  imgee.badge(f"{fa.ICON_FA_CHECK} OK", imgee.BadgeVariant.success)
  imgee.markdown.text(f"{fa.ICON_FA_TRIANGLE_EXCLAMATION} **Check the fuel**")

These are characters in text, not icon names: :func:`icon` and :func:`icon_button` take only ImGee's vector icon
names. ``imgee.icon("ICON_FA_GEAR")`` draws ImGee's own gear vector icon, not a FontAwesome icon: ``"ICON_FA_GEAR"`` is simply a
known alias of the ``gear`` vector icon. A window
created with its own fonts gets Font Awesome merged into its default font too; fonts a plugin adds itself do not.
