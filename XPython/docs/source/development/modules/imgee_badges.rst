ImGee Badges
============

.. py:currentmodule:: imgee

To use::

  import imgee

Small labels: status badges, pills, and keyboard key caps. Each is sized to its
text and drawn as one ImGui item, so ``imgui.same_line()`` and tooltips work as with any item::

  imgee.badge("ONLINE", imgee.BadgeVariant.success, icon="check")
  imgui.same_line()
  imgee.kbd("Ctrl+S")
  imgee.timed_tooltip.text("Save")

.. image:: /images/imgee_badge_ctrl.png
     :scale: 50%
          
Colors come from a :class:`BadgeVariant`, or are your own (see :ref:`imgee-color`).
The same badges are available inline in Markdown: ``<badge success>ONLINE</badge>``, ``<kbd>Ctrl+S</kbd>``
(see :doc:`imgee_markdown`).

.. py:function:: badge(text=None, colors=BadgeVariant.default, icon=None, icon_size=None, rounding=None) -> None

   :param str | None text: Text (None: the icon only)
   :param BadgeVariant | Color | tuple[Color, Color] colors: A :class:`BadgeVariant`, a background color (the text
      is then black or white), or ``(background, text)`` colors, See :ref:`imgee-color`
   :param str | int | None icon: Icon before the text: a registered image name (see :func:`register_memory_image`),
      a vector icon name (see :func:`vector_icon_names`), or a texture id
   :param imgui.ImVec2 | None icon_size: Icon size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: from the
      font; a registered image: its own size)
   :param float | None rounding: Corner radius in pixels (None: ImGee's)

   A small rounded label, sized to its text. An unknown icon name raises ``ValueError``. A registered image with the
   same name as a vector icon is used instead of the vector icon:

   .. code::

      for i in imgee.BadgeVariant:
          imgee.badge(f'{i}', i)

      imgui.dummy((0, 50))
      imgee.badge("ONLINE", imgee.BadgeVariant.success, icon="check")
      imgee.badge("CUSTOM", ((0.9, 0.7, 0.1, 1.0), (0, 0, 0, 1)))

   .. image:: /images/imgee_badges.png
              :scale: 50%

.. py:function:: pill(text=None, colors=BadgeVariant.default, icon=None, icon_size=None) -> None

   :param str | None text: Text (None: the icon only)
   :param BadgeVariant | Color | tuple[Color, Color] colors: As :func:`badge`
   :param str | int | None icon: As :func:`badge`
   :param imgui.ImVec2 | None icon_size: As :func:`badge`

   As :func:`badge`, fully rounded at the ends.

.. py:function:: kbd(key_label, colors=None) -> None

   :param str key_label: Key text, e.g. ``'Ctrl+C'``
   :param BadgeVariant | Color | tuple[Color | None, Color | None] | None colors: None: the theme's key cap colors;
      a :class:`BadgeVariant`, a background color, or ``(background, text)`` colors (See :ref:`imgee-color`), either of which may be None
      (the theme's)

   A keyboard key cap, e.g. ``imgee.kbd("Ctrl+C")``. Color it with a :class:`BadgeVariant`, or with your own colors;
   without either, it uses the theme's key cap colors.

   Compare the three different shapes, and note the "3d" effect and different default color for ``kbd()``.
   
   .. image:: /images/imgee_badge_pill_kbd.png
              :scale: 50%

.. py:class:: BadgeVariant

   Color schemes for :func:`badge`, :func:`pill` and :func:`kbd`.

   .. py:attribute:: default
      :value: 0

   .. py:attribute:: primary
      :value: 1

   .. py:attribute:: success
      :value: 2

   .. py:attribute:: warning
      :value: 3

   .. py:attribute:: danger
      :value: 4

   .. py:attribute:: info
      :value: 5
    
