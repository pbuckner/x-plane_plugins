ImGee Typography
================

.. py:currentmodule:: imgee

To use::

  from imgui_bundle import imgui
  import imgee

Two complementary tools (``extensions/Typography``):

* **Font roles** name the fonts of a design -- regular, title, small, bold, monospace, ... -- so code asks for a
  *role* rather than a particular font. ImGee's :doc:`Markdown <imgee_markdown>`, tooltips and styled text use the
  roles too: once you assign a bold font, ``**bold**`` text is drawn with it.

* **Styled text** draws a line of rich text from simple tags, without the cost of full Markdown.

Font Roles
----------

Roles are set for each window. Load the fonts, then assign them -- from within the window's draw callback, as
fonts belong to the window's ImGui::

  def draw(windowID, refCon):
      if not refCon['fonts']:
          atlas = imgui.get_io().fonts
          imgee.set_font_role(imgee.ImFontRole.bold, atlas.add_font_from_file_ttf(bold_ttf, 16))
          imgee.set_font_role(imgee.ImFontRole.monospace, atlas.add_font_from_file_ttf(mono_ttf, 15))
          refCon['fonts'] = True
      imgee.mono_text("sim/cockpit2/gauges/indicators/airspeed_kts_pilot")
      imgee.markdown.text("**Bold** now uses the bold font")

ImGee's own fonts -- Roboto Regular, Bold, Italic, Bold Italic, Medium, Light, and Roboto Mono -- are in the
folder ``imgee.FONT_DIR``::

  bold_ttf = os.path.join(imgee.FONT_DIR, "Roboto-Bold.ttf")
  mono_ttf = os.path.join(imgee.FONT_DIR, "RobotoMono-Regular.ttf")

A role with no font of its own falls back to a related one: for example, ``heading1`` uses ``bold_large``, then
``title``; ``tiny`` uses ``small``.

If a window has no font roles when imgee is first used in one of its frames, imgee loads ImGee's Roboto fonts
and assigns them (see :func:`load_fonts`) -- without them, Markdown would show **bold** in the body font
and *italic* greyed out. Assigning any role yourself (:func:`set_font_role`), before or during the first frame,
turns this off for that window. (xp_imgui windows assign these fonts themselves.)

.. py:class:: ImFontRole

   .. py:attribute:: regular

      The main font.

   .. py:attribute:: title

      Section headings and dialog titles.

   .. py:attribute:: small

      Captions and secondary text.

   .. py:attribute:: bold

      Strong emphasis, table headings.

   .. py:attribute:: bold_large

      Banners and major readouts.

   .. py:attribute:: monospace

      Datarefs, callsigns, frequencies, code.

   .. py:attribute:: italic

      Hints and citations.

   .. py:attribute:: monospace_medium

      Numeric readouts.

   .. py:attribute:: bold_italic

      Strong, soft emphasis.

   .. py:attribute:: heading1
   .. py:attribute:: heading2
   .. py:attribute:: heading3

      Markdown ``#``, ``##`` and ``###`` headings.

   .. py:attribute:: tiny

      Footnotes and very small text.

   .. py:attribute:: count

      The number of roles.

.. py:function:: set_font_role(role, font) -> None

   :param ImFontRole role: Font role (:class:`ImFontRole`)
   :param ImFont font: A font in this window's atlas (``io.fonts.add_font_from_file_ttf(...)``)

   Use *font* for *role* in the current window: Markdown's bold, italic, code and headings, and :func:`title_text` and
   friends, use the fonts given here. Set them in the window's draw callback after adding the fonts to its atlas::

     io = imgui.get_io()
     imgee.set_font_role(imgee.ImFontRole.bold, io.fonts.add_font_from_file_ttf(bold_path, 16))

   Roles are kept per window, since each window has its own fonts.

.. py:function:: load_fonts(size=None) -> bool

   :param float size: Size in pixels (None: the current font size)
   :return: bool

   Load ImGee's Roboto Bold, Italic, Bold Italic and Roboto Mono into the current window's atlas and assign them as
   its ``bold``, ``italic``, ``bold_italic`` and ``monospace`` (and ``monospace_medium``) roles, with Roboto Regular at
   0.85 times the size as ``small``, and Roboto Bold at 1.5, 1.25 and 1.12 times as ``bold_large``, ``title`` and
   ``heading3``: Markdown's ``#``, ``##`` and ``###`` headings. False if a font file is missing. imgee does this
   by itself unless you assign roles first; call it to choose the size.

.. py:function:: clear_font_roles() -> None

   Forget the current window's font roles.

.. py:function:: get_font(role) -> ImFont | None

   :param ImFontRole role: Font role (:class:`ImFontRole`)
   :return: ImFont | None

   The font used for *role* in the current window (falling back to related roles, then the default font).

.. py:function:: push_font_role(role) -> None

   :param ImFontRole role: Font role (:class:`ImFontRole`)

   Draw with the font of *role* until :func:`pop_font_role`.

.. py:function:: pop_font_role() -> None

   End :func:`push_font_role`.


Text in a role's font:

.. py:function:: title_text(text) -> None

   :param str text: Text

   Text in the title font role.

.. py:function:: title_text_unformatted(text) -> None

   :param str text: Text

   As :func:`title_text`.

.. py:function:: small_text(text) -> None

   :param str text: Text

   Text in the small font role.

.. py:function:: small_text_unformatted(text) -> None

   :param str text: Text

   As :func:`small_text`.

.. py:function:: tiny_text(text) -> None

   :param str text: Text

   Text in the tiny font role.

.. py:function:: tiny_text_unformatted(text) -> None

   :param str text: Text

   As :func:`tiny_text`.

.. py:function:: mono_text(text) -> None

   :param str text: Text

   Text in the monospace font role.

.. py:function:: mono_text_unformatted(text) -> None

   :param str text: Text

   As :func:`mono_text`.

.. py:function:: bold_italic_text(text) -> None

   :param str text: Text

   Text in the bold italic font role.

.. py:function:: bold_italic_text_unformatted(text) -> None

   :param str text: Text

   As :func:`bold_italic_text`.


Styled Text
-----------

Styled text takes the inline tags of :doc:`Markdown <imgee_markdown>` -- colors, sizes, ``<b>`` and ``<i>``,
badges, pills, key caps and icons -- for one paragraph, without Markdown's block structure::

  imgee.styled_text("Altitude: <huge>35000</huge> <small>FT</small> | <pill green>ONLINE</pill>")

.. py:function:: styled_text(text) -> None

   :param str text: Text

   Text with inline style tags -- colors, ``<b>``, ``<i>``, sizes (``<small>``, ``<huge>``), pills, icons -- without
   the cost of full Markdown::

     imgee.styled_text("Transponder <color=green>ACTIVE</color> on <b>XPDR1</b>")

   The tags, which can be nested (``<b><color=red>text</color></b>``):

   .. list-table::
      :widths: 25 75

      * - Style
        - ``<b>``, ``<i>``, ``<mono>``
      * - Color
        - ``<color=gold>``, ``<color=#ff8800>``: the colors of :func:`markdown.register_style_tag`, except ``light`` and
          ``dark``
      * - Size
        - ``<tiny>``, ``<small>``, ``<big>``, ``<large>``, ``<huge>``, ``<regular>``, ``<h1>``, ``<h2>``, ``<h3>``
      * - Badges, icons
        - ``<badge>``, ``<pill>``, ``<kbd>``, ``<icon name/>``: see :doc:`imgee_badges` and :doc:`imgee_icons`

   Anything else is shown as typed: Markdown such as ``**bold**``, Markdown's other tags, and tags of your own. For those,
   use :func:`markdown.text`.

.. py:function:: styled_text_unformatted(text) -> None

   :param str text: Text

   As :func:`styled_text`.

.. py:function:: styled_text_wrapped(text) -> None

   :param str text: Text

   As :func:`styled_text`, wrapped at the window's edge.

.. py:function:: styled_text_wrapped_unformatted(text) -> None

   :param str text: Text

   As :func:`styled_text_wrapped`.

