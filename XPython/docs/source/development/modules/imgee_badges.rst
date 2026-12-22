ImGee Badges
============

.. py:currentmodule:: imgee

To use::

  import imgee

Small labels: status badges, pills, tags, and keyboard key caps. Each is sized to its
text and drawn as one ImGui item, so ``imgui.same_line()`` and tooltips work as with any item::

  imgee.badge("ONLINE", imgee.BadgeVariant.success, icon_name="check")
  imgui.same_line()
  imgee.kbd("Ctrl+S")
  imgee.timed_tooltip.text("Save")

Colors come from a :class:`BadgeVariant`, or are your own (see :ref:`imgee-conventions`).
The same badges are available inline in Markdown: ``<badge success>ONLINE</badge>``, ``<kbd>Ctrl+S</kbd>``
(see :doc:`imgee_markdown`).

.. py:function:: badge(text, variant=BadgeVariant.default, custom_rounding=-1.0, icon=0, icon_size=None, icon_name=None) -> None
                 badge(text, bg_col, fg_col=None, custom_rounding=-1.0, icon=0, icon_size=None, icon_name=None) -> None
                 badge(icon, bg_col=(0.25, 0.25, 0.30, 1.0), custom_rounding=-1.0, icon_size=None) -> None

   :param str text: Text
   :param BadgeVariant variant: Colors: :class:`BadgeVariant`
   :param float custom_rounding: Corner radius in pixels (-1: ImGee's)
   :param int icon: Icon texture id (0: none)
   :param ImVec2 | None icon_size: Icon size in pixels, ``ImVec2`` or ``(w, h)`` (None: from the font)
   :param str | None icon_name: Vector icon or memory image shown with the text
   :param Color bg_col: Background color
   :param Color | None fg_col: Text color (None: automatic)

   A small rounded label, sized to its text. The first form colors it with a :class:`BadgeVariant`; the second with
   your own colors; the third draws only an icon image::

     imgee.badge("ONLINE", imgee.BadgeVariant.success, icon_name="check")
     imgee.badge("CUSTOM", (0.9, 0.7, 0.1, 1.0), fg_col=(0, 0, 0, 1))

.. py:function:: pill(text, variant=BadgeVariant.default, icon=0, icon_size=None, icon_name=None) -> None
                 pill(text, bg_col, fg_col=None, icon=0, icon_size=None, icon_name=None) -> None
                 pill(icon, bg_col=(0.20, 0.50, 0.95, 1.0), icon_size=None) -> None

   :param str text: Text
   :param BadgeVariant variant: Colors: :class:`BadgeVariant`
   :param int icon: Icon texture id (0: none)
   :param ImVec2 | None icon_size: Icon size in pixels, ``ImVec2`` or ``(w, h)`` (None: from the font)
   :param str | None icon_name: Vector icon or memory image shown with the text
   :param Color bg_col: Background color
   :param Color | None fg_col: Text color (None: automatic)

   As :func:`badge`, fully rounded at the ends.

.. py:function:: tag(text, variant=BadgeVariant.default, custom_rounding=-1.0) -> None
                 tag(text, bg_col, fg_col=None, custom_rounding=-1.0) -> None

   :param str text: Text
   :param BadgeVariant variant: Colors: :class:`BadgeVariant`
   :param float custom_rounding: Corner radius in pixels (-1: ImGee's)
   :param Color bg_col: Background color
   :param Color | None fg_col: Text color (None: automatic)

   A label with square-ish corners, e.g. for categories; otherwise as :func:`badge`.

.. py:function:: kbd(key_label, variant) -> None
                 kbd(key_label, bg_col=None, fg_col=None) -> None

   :param str key_label: Key text, e.g. ``'Ctrl+C'``
   :param BadgeVariant variant: Colors: :class:`BadgeVariant`
   :param Color | None bg_col: Background color
   :param Color | None fg_col: Text color (None: automatic)

   A keyboard key cap, e.g. ``imgee.kbd("Ctrl+C")``. Color it with a :class:`BadgeVariant`, or with your own colors;
   without either it uses the theme's key cap colors.

   Aliases:

   .. py:function:: key(...)
                    key_cap(...)

.. py:function:: badge_named(image_name, text=None, bg_col=(0.25, 0.25, 0.30, 1.0), fg_col=None, custom_rounding=-1.0, icon_size=None) -> None
                 badge_named(image_name, bg_col, fg_col=None, custom_rounding=-1.0, icon_size=None) -> None

   :param str image_name: Registered memory image name
   :param str | None text: Text
   :param Color bg_col: Background color
   :param Color | None fg_col: Text color (None: automatic)
   :param float custom_rounding: Corner radius in pixels (-1: ImGee's)
   :param ImVec2 | None icon_size: Icon size in pixels, ``ImVec2`` or ``(w, h)`` (None: from the font)

   A badge showing a registered memory image (see :func:`register_memory_image`), with optional text.

.. py:function:: pill_named(image_name, text=None, bg_col=(0.20, 0.50, 0.95, 1.0), fg_col=None, icon_size=None) -> None
                 pill_named(image_name, bg_col, fg_col=None, icon_size=None) -> None

   :param str image_name: Registered memory image name
   :param str | None text: Text
   :param Color bg_col: Background color
   :param Color | None fg_col: Text color (None: automatic)
   :param ImVec2 | None icon_size: Icon size in pixels, ``ImVec2`` or ``(w, h)`` (None: from the font)

   As :func:`badge_named`, fully rounded at the ends.


.. py:class:: BadgeVariant

   Color schemes for :func:`badge`, :func:`pill`, :func:`tag` and :func:`kbd`.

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

