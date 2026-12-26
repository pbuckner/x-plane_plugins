ImGee Markdown
==============

.. py:currentmodule:: imgee

To use::

  import imgee
  imgee.markdown.text("...")      # or imgee.md.text("...")

Render Markdown text in an ImGui window -- for help panels, release notes, status displays, or any rich text
(``extensions/Markdown``)::

  imgee.markdown.text("""
  # Flight Operations
  The **Autopilot** manages the aircraft's path.

  | Mode | Status | Minimum Speed |
  | :--- | :---: | :--- |
  | **LNAV** | <badge=success>ENGAGED</badge> | `V2 + 15` |
  | **VNAV** | <badge=warning>ARMED</badge> | `250 KTS` |

  > [!NOTE]
  > Set altimeters to standard pressure passing the transition altitude.
  """)

The same Markdown is used by :doc:`tooltips <imgee_tooltip>` and the :doc:`document viewer <imgee_viewer>`.

Supported Markdown
------------------

Every feature is shown, with what to write and how it looks, in :doc:`imgee_markdown_examples`.

* **Text**: headings (``#``, ``##``, ``###``), **bold**, *italic*, ``code``, links, bullet and numbered lists,
  horizontal rules, and ``> blockquotes`` (which may be nested).

* **Tables**, as in GitHub Markdown, with column alignment. Click a column heading to sort (ascending, descending,
  original order); drag column dividers to resize.

* **Callouts**, as on GitHub: ``> [!NOTE]``, ``> [!TIP]``, ``> [!IMPORTANT]``, ``> [!WARNING]`` and ``> [!CAUTION]``,
  each with its own icon and color. They may contain tables and code blocks.

* **Code blocks**, fenced with ``````` ``` ```````, shaded, with a copy-to-clipboard button. ``python``, ``lua``,
  ``cpp`` and ``markdown`` blocks are syntax highlighted.

* **Images**: ``![alt](name)``, where *name* is an image registered with :func:`register_memory_image` (see
  `Images`_). Images can be sized, aligned and floated, with text flowing around them: for example
  ``<img src="name" align="right" width="200"/>``.

* **Links** to web pages, and local documents, open in your browser or viewer when clicked (see :func:`open_url`);
  ``[Installation](#installation)`` scrolls to a heading in the :doc:`document viewer <imgee_viewer>`.

* **Inline tags**, which (except ``<bg>``) work in :func:`styled text <styled_text>` too:

  * ``<badge>``, ``<pill>``, ``<kbd>``: :doc:`capsules <imgee_badges>`, for example ``<badge=success>ON</badge>``,
    ``<pill bg=#1e3a5f fg=gold>NAV</pill>``, ``<kbd>Ctrl+C</kbd>``
  * ``<icon name/>`` or, in Markup only, ``:name:``: a :doc:`vector icon <imgee_icons>`
  * ``<color=cyan>``, ``<bg>``: text and background color
  * ``<tiny>``, ``<small>``, ``<big>``, ``<large>``, ``<huge>``: text size

  Colors are names (``white``, ``gold``, ``cyan``, ...), semantic names (``success``, ``warning``, ``danger``,
  ``info``, ...) or hex: ``#RGB``, ``#RGBA``, ``#RRGGBB`` or ``#RRGGBBAA``.

* **Your own tags**: see `Custom Tags`_.

Bold, italic, monospace and headings use the window's :doc:`font roles <imgee_typography>`, when set.

Rendering
---------

.. py:currentmodule:: imgee.markdown

.. py:function:: text(text, wrap=True, config=None) -> None

   :param str text: Markdown text
   :param bool wrap: True: long lines wrap; False: each line stays one line, however long
   :param MarkdownConfig | None config: Markdown configuration (None: the default)

   Draw Markdown at the cursor::

     imgee.markdown.text("# Checklist\n* **Fuel** -- both tanks\n* <kbd>Ctrl+F</kbd> -- fuel page")

   .. image:: /images/imgee_md_text.png
              :scale: 50%

   Lines wrap at:

   .. rst-class:: compact

   * the edge of the window (or of the table column),
   * the width in :attr:`MarkdownConfig.wrap_width <imgee.MarkdownConfig.wrap_width>`, or
   * the position set with ``imgui.push_text_wrap_pos()``.

   With ``wrap=False`` they never wrap, whatever the configuration says.

.. py:function:: text_link(text, wrap=True, config=None) -> LinkClickResult

   :param str text: Markdown text
   :param bool wrap: As :func:`text`
   :param MarkdownConfig | None config: Markdown configuration (None: the default)
   :return: LinkClickResult -- True when the text is clicked

   Same as :func:`text`, and the whole text can be clicked, similar to a button::

     if imgee.markdown.text_link("Open the **avionics** settings"):
        self.toggle = not self.toggle
     if self.toggle:
        imgui.text("Clicked!")

   .. image:: /images/imgee_md_text_link.gif
              
   This is not needed for the links *in* a markdown text such as, ``[X-Plane](https://www.x-plane.com)``, as they open without
   requiring this function.  (See also :ref:`imgee-links`.)

.. py:function:: button(label, tooltip_markdown="", size=None, tooltip_wrap_width=400.0, tooltip_allowed=True) -> bool

   :param str label: Label, in Markdown (text after ``##`` is not shown, as in ImGui)
   :param str tooltip_markdown: Markdown tooltip (empty: none)
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :param float tooltip_wrap_width: Tooltip wrap width in pixels
   :param bool tooltip_allowed: False: no tooltip this frame
   :return: bool -- True when clicked

   A button whose label is Markdown, optionally with a Markdown tooltip::

     if imgee.markdown.button("**Run** <kbd>Ctrl+Enter</kbd>", "Run the editor's code"):
        self.toggle = not self.toggle
     if self.toggle:
        imgui.text("Clicked!")

   .. image:: /images/imgee_md_button.gif
              
.. py:function:: calc_text_size(text, wrap_width=0.0, font_scale=0.0, config=None) -> imgui.ImVec2

   :param str text: Markdown text
   :param float wrap_width: Wrap width in pixels (0: no wrapping)
   :param float font_scale: Font scale (0: the current one)
   :param MarkdownConfig | None config: Markdown configuration (None: the default)
   :return: :class:`imgui.ImVec2`

   The size *text* would take, without drawing it -- for example to size a window to fit its content.

For a Markdown tooltip, see :func:`imgee.timed_tooltip.text_md`.


Custom Tags
-----------

Register tags once, outside of your draw routine or before your window first draws; they are then available in
all Markdown, in every window (but not in :func:`styled text <imgee.styled_text>`).

.. py:function:: register_style_tag(tag_name, default_style_params) -> None

   :param str tag_name: Tag name: ``<name>...</name>`` in Markdown
   :param str default_style_params: Style words, separated by spaces (see below)

   Add a style tag: ``<name>text</name>`` draws *text* with the given style, e.g.
   ``imgee.markdown.register_style_tag("alert", "#ff4444 bold")``.

   The style words, in any order:

   .. list-table::
      :header-rows: 1
      :widths: 40 60

      * - Word
        - Effect
      * - ``bold``, ``italic``, ``bolditalic``
        - Bold, italic, or both
      * - ``mono``
        - The code font (``bold`` and ``italic`` have no effect with it)
      * - ``underline``, ``strike``
        - A line under, or through, the text
      * - a color, or ``fg=`` and a color
        - Text color: ``gold``, ``fg=gold``
      * - ``bg=`` and a color
        - Background color: ``bg=#ff4444``. Without a text color, the text is dark on a bright background, and white on a
          dark one.

   A color is one of:

   .. list-table::
      :widths: 40 60

      * - a name
        - ``red``, ``green``, ``blue``, ``yellow``, ``orange``, ``purple``, ``cyan``, ``magenta``, ``gold``, ``white``,
          ``black``, ``gray``, ``light``, ``dark``
      * - a meaning
        - ``danger``, ``warning``, ``success``, ``info``
      * - a number
        - ``#RGB``, ``#RGBA``, ``#RRGGBB``, ``#RRGGBBAA``

   Words which are not known are ignored.

   More words can be given when the tag is actually used: these additional styles are added to the tag's own::

     <alert underline>text</alert>

   .. code::

      imgee.markdown.register_style_tag("alert", "#ff4444 bold 20 bg=yellow")
      imgee.markdown.text("<alert underline>Caution</alert> overheating event")
    
   .. image:: /images/imgee_md_custom_style.png
              :scale: 50%
                      
   To change its text color, you could use ``fg=``. For example: ``<alert fg=magenta>text</alert>``.

   The same words work in ``<style ...>text</style>``, without registering a tag.

.. py:function:: register_tag_alias(tag_name, format_template) -> None

   :param str tag_name: Tag name: ``<name>...</name>`` in Markdown
   :param str format_template: Markdown in which ``%s`` is replaced by the tag's text

   Add a tag which expands to Markdown: ``%s`` in *format_template* is replaced by the tag's text::

     imgee.markdown.register_tag_alias("alert", "<huge underline yellow>%s</huge>")
     imgee.markdown.text("<alert>Caution</alert>")

   .. image:: /images/imgee_md_custom_tag.png
              :scale: 50%

.. py:function:: register_tag(tag_name, callback) -> None

   :param str tag_name: Tag name: ``<name>...</name>`` in Markdown
   :param Callable[[str, str], None] callback: Called with ``(inner_text, param)`` while rendering

   Add a custom inline tag: while Markdown renders, ``<name param>inner text</name>`` calls
   ``callback(inner_text, param)``, which draws with ``imgui`` / ``imgee`` calls::

     def unit(text, param):
         imgee.styled_text(f"<pill #3498db>{text}</pill> <small>{param or 'UNITS'}</small>")

     imgee.markdown.register_tag("unit", unit)
     imgee.markdown.txt("<unit ft>35000</unit>")

   .. image:: /images/imgee_md_custom_inline_tag.png
              :scale: 50%
                      
   The callback's second parameter, *param*, consists of *all* of the remaining text within the tag::

     <unit one>     -> param = "one"
     <unit one two> -> param = "one two"

   If you want to add style to your registered tag, you need to handle that within your callback, for example::

     def unit(text, param):
         units = param.split(' ')[0]
         if units in ('ft', 'm'):
             style = ' '.join(param.split(' ')[1:])
         else:
             units = 'UNITS'
             style = param
         imgee.styled_text(f"<pill #3498db {style}>{text}</pill> <small>{units}</small>")

     imgee.markdown.register_tag("unit", unit)
     imgee.markdown.txt("<unit ft bold red>35000</unit>")

   .. image:: /images/imgee_md_custom_inline_tag2.png
              :scale: 50%

   Errors in the callback are logged, never raised through ImGee. Tags are global: one registration serves every window.

.. py:currentmodule:: imgee


Images
------

Images are registered by name, from the bytes of an image file (PNG, JPEG, BMP, GIF or TGA), and can then be used
by name: as ``![alt](name)`` and ``<img src="name">`` in Markdown, the *icon* parameter of
:doc:`badges and pills <imgee_badges>`, and with :func:`image`. (XPPython3 reads no image files or web addresses
embedded in text, for Markdown: register the images you use.) Registration can and should occur outside of the draw callback::

  with open(os.path.join(myDir, "logo.png"), "rb") as fp:
      ok, w, h = imgee.register_memory_image("logo", fp.read())
  ...
  imgee.markdown.text("![Our logo](logo)\n\nWelcome!")

The bytes need not come from a file. An image you draw -- for example with Pillow, which XPPython3 installs -- works
the same way, saved as PNG into memory. A pentagon::

  import io
  import math
  from PIL import Image, ImageDraw

  size = 64
  img = Image.new("RGBA", (size, size), (0, 0, 0, 0))                     # transparent background
  c, r = size / 2, size / 2 - 2
  points = [(c + r * math.sin(2 * math.pi * k / 5), c - r * math.cos(2 * math.pi * k / 5)) for k in range(5)]
  ImageDraw.Draw(img).polygon(points, fill=(255, 160, 0, 255))
  buf = io.BytesIO()
  img.save(buf, format="PNG")
  ok, w, h = imgee.register_memory_image("pentagon", buf.getvalue())      # (True, 64, 64)
  ...
  imgee.markdown.text("A pentagon: ![pentagon](pentagon)")

.. py:function:: register_memory_image(name, data) -> (bool, int, int)

   :param str name: The image's name
   :param bytes data: The contents of an image file
   :return: (ok, width, height): ok is False if *data* could not be decoded

   Images are shared by all windows.

.. py:function:: unregister_memory_image(name) -> None

   :param str name: The image's name

   Forget the named image.

.. py:function:: has_memory_image(name) -> bool

   :return: True if an image is registered with that name.

.. py:function:: memory_image_names() -> list[str]

   :return: The names of the registered images, sorted.

.. py:function:: image(name, size=None) -> bool

   :param str name: The image's name
   :param imgui.ImVec2 | None size: Size to draw (None: the image's own)
   :return: False if there is no such image

   Draw a registered image, as ``imgui.image()`` does.


Lightbox and Clipboard
----------------------

.. py:function:: is_markdown_lightbox_open() -> bool

   :return: bool

   True while a Markdown image is shown enlarged (its lightbox is open) this frame.


Configuration
-------------

.. py:class:: MarkdownConfig()

   Markdown rendering options, for the *config* parameter of the functions above. Fonts are not among them: they come from
   the window's font roles (see :func:`set_font_role`), with or without a configuration of your own. For example::

     # once
     self.config = imgee.MarkdownConfig()
     self.config.show_image_captions = True
     self.config.wrap_width = 400
     # each frame
     imgee.markdown.text(BRIEFING, config=self.config)

   .. py:attribute:: wrap_width
      :type: float

      Where lines wrap, in pixels. 0 (the default): at the edge of the window. Negative: lines do not wrap.

   .. py:attribute:: bullet_spacing
      :type: float

      Space between a bullet and its text, in pixels. 0 (the default): 4 pixels.

   .. py:attribute:: tab_size
      :type: int

      Width of a tab in a code block, in characters. Default 4.

   .. py:attribute:: show_code_copy_button
      :type: bool

      True (the default): code blocks have a *Copy* button.

   .. py:attribute:: default_markdown_code_block_preview
      :type: bool

      True (the default): a ``markdown`` code block is first shown as *Preview*; False: as *Raw*. The reader can switch.

   .. py:attribute:: enable_table_tooltips
      :type: bool

      True (the default): table headings and dividers have tooltips, on sorting and resizing.

   .. py:attribute:: table_flags
      :type: int

      ImGui table flags for tables (:class:`imgui.TableFlags_`). 0 (the default): ImGee's own choice, with borders and
      alternating row colors.

   .. py:attribute:: show_image_captions
      :type: bool

      True: every image has its ``[text]`` as a caption below it. False (the default): only those with ``caption``.

   .. py:attribute:: enable_image_lightbox
      :type: bool

      True: a click enlarges any image. False (the default): only those with ``lightbox``.

   .. py:attribute:: underline_with_underscores
      :type: bool

      True: ``__text__`` is underlined. False (the default): it is bold.

   .. py:attribute:: emphasis_chars
      :type: str | None

      The characters which mark emphasis. The default is ``*_`~$+``; without ``_``, for example, underscores are ordinary
      characters.

   .. py:attribute:: link_icon
      :type: str | None

      Text put before *Open in browser* in the tooltip of a web link. Default: none.

   .. py:attribute:: base_dir
      :type: str | None

      Has no effect here: Markdown shows only registered images (see `Images`_). The :doc:`document viewer <imgee_viewer>`,
      which does read image files, has its own: :attr:`DocumentViewerConfig.base_dir`.
