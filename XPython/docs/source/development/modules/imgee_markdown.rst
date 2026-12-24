ImGee Markdown
==============

.. py:currentmodule:: imgee

To use::

  import imgee
  imgee.markdown.text_wrapped("...")      # or imgee.text_wrapped_md("..."), imgee.md.text_wrapped("...")

Render Markdown text in an ImGui window -- for help panels, release notes, status displays, or any rich text
(``extensions/Markdown``)::

  imgee.markdown.text_wrapped("""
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

* **Inline tags**, which work in :func:`styled text <styled_text>` too:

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

C++ has the same functions under several names; all are here. ``ImGui::Markdown`` is the sub-module
``imgee.markdown`` (also ``imgee.md``); the shorthands ``ImGui::TextMD`` and friends are in ``imgee``.

.. py:currentmodule:: imgee.markdown

.. py:function:: text(markdown_text, config_override=None) -> None
                 text(markdown_text, wrap_width, config_override=None) -> None
                 text(markdown_text, wrap_size, config_override=None) -> None

   :param str markdown_text: Markdown text
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)
   :param float wrap_width: Wrap width in pixels (0: none / the window's)
   :param imgui.ImVec2 wrap_size: Wrap width and maximum height, :class:`imgui.ImVec2` or ``(w, h)``

   Render Markdown at the cursor. With *wrap_width* (or *wrap_size*), wrap at that width; otherwise lines run as long as
   they are::

     imgee.markdown.text("# Checklist\n* **Fuel** -- both tanks\n* <kbd>Ctrl+F</kbd> -- fuel page")

   Alias:

   .. py:function:: text_md(...)

.. py:function:: text_wrapped(markdown_text, config_override=None) -> None
                 text_wrapped(markdown_text, wrap_width, config_override=None) -> None
                 text_wrapped(markdown_text, wrap_size, config_override=None) -> None

   :param str markdown_text: Markdown text
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)
   :param float wrap_width: Wrap width in pixels (0: none / the window's)
   :param imgui.ImVec2 wrap_size: Wrap width and maximum height, :class:`imgui.ImVec2` or ``(w, h)``

   As :func:`text`, wrapping at the window's edge (or the given width).

   Alias:

   .. py:function:: text_wrapped_md(...)

.. py:function:: text_unformatted(text, config_override=None) -> None

   :param str text: Text
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)

   As :func:`text`.

.. py:function:: text_link(markdown_text, config_override=None) -> LinkClickResult
                 text_link(markdown_text, wrap_width, config_override=None) -> LinkClickResult
                 text_link(markdown_text, wrap_size, config_override=None) -> LinkClickResult

   :param str markdown_text: Markdown text
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)
   :param float wrap_width: Wrap width in pixels (0: none / the window's)
   :param imgui.ImVec2 wrap_size: Wrap width and maximum height, :class:`imgui.ImVec2` or ``(w, h)``
   :return: LinkClickResult

   As :func:`text`. Returns True when a link in it is clicked (the link opens; see :ref:`imgee-links`).

   Aliases:

   .. py:function:: text_md_link(...)
                    text_markdown_link(...)

.. py:function:: text_wrapped_link(markdown_text, config_override=None) -> LinkClickResult
                 text_wrapped_link(markdown_text, wrap_width, config_override=None) -> LinkClickResult
                 text_wrapped_link(markdown_text, wrap_size, config_override=None) -> LinkClickResult

   :param str markdown_text: Markdown text
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)
   :param float wrap_width: Wrap width in pixels (0: none / the window's)
   :param imgui.ImVec2 wrap_size: Wrap width and maximum height, :class:`imgui.ImVec2` or ``(w, h)``
   :return: LinkClickResult

   As :func:`text_wrapped`. Returns True when a link in it is clicked.

.. py:function:: text_unformatted_link(text, config_override=None) -> LinkClickResult

   :param str text: Text
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)
   :return: LinkClickResult

   As :func:`text_link`.

.. py:function:: calc_markdown_size(markdown_text, wrap_width=0.0, font_scale=0.0, config_override=None) -> imgui.ImVec2

   :param str markdown_text: Markdown text
   :param float wrap_width: Wrap width in pixels (0: no wrapping)
   :param float font_scale: Font scale (0: the current one)
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)
   :return: :class:`imgui.ImVec2`

   The size *markdown_text* would take, without drawing it -- for example to size a window to fit its content.

.. py:function:: calc_size(markdown_text, wrap_width=0.0, font_scale=0.0, config_override=None) -> imgui.ImVec2

   :param str markdown_text: Markdown text
   :param float wrap_width: Wrap width in pixels (0: no wrapping)
   :param float font_scale: Font scale (0: the current one)
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)
   :return: :class:`imgui.ImVec2`

   As :func:`calc_markdown_size`.

.. py:function:: calc_text_size(markdown_text, wrap_width=0.0, font_scale=0.0, config_override=None) -> imgui.ImVec2

   :param str markdown_text: Markdown text
   :param float wrap_width: Wrap width in pixels (0: no wrapping)
   :param float font_scale: Font scale (0: the current one)
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)
   :return: :class:`imgui.ImVec2`

   As :func:`calc_markdown_size`.

.. py:function:: button(label, size=None, tooltip_markdown="", tooltip_wrap_width=400.0, tooltip_allowed=True) -> bool
                 button(label, tooltip_markdown, tooltip_wrap_width=400.0, tooltip_allowed=True, size=None) -> bool

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :param str tooltip_markdown: Markdown tooltip (empty: none)
   :param float tooltip_wrap_width: Tooltip wrap width in pixels
   :param bool tooltip_allowed: False: no tooltip this frame
   :return: bool

   A button whose label is Markdown, optionally with a Markdown tooltip::

     if imgee.markdown.button("**Run** <kbd>Ctrl+Enter</kbd>", "Run the editor's code"):
         self.run()

.. py:function:: button_md(label, size=None, tooltip_markdown="", tooltip_wrap_width=400.0, tooltip_allowed=True) -> bool
                 button_md(label, tooltip_markdown, tooltip_wrap_width=400.0, tooltip_allowed=True, size=None) -> bool

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :param str tooltip_markdown: Markdown tooltip (empty: none)
   :param float tooltip_wrap_width: Tooltip wrap width in pixels
   :param bool tooltip_allowed: False: no tooltip this frame
   :return: bool

   As :func:`button`.

.. py:function:: delayed_tooltip_md(markdown_text, wrap_width=400.0, delay_frames=30, is_allowed=True) -> bool
                 delayed_tooltip_md(id, markdown_text, wrap_width=400.0, delay_frames=30, is_allowed=True) -> bool

   :param str markdown_text: Markdown text
   :param float wrap_width: Tooltip wrap width in pixels
   :param int delay_frames: Frames the mouse rests before the tooltip shows
   :param bool is_allowed: False: no tooltip this frame
   :param int id: Item id: an ``int`` ImGuiID (``imgui.get_id(...)``)
   :return: bool

   A Markdown tooltip for the preceding item, after the mouse rests on it for *delay_frames* frames.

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

   As ``imgee.select_pulldown_md``.


.. py:currentmodule:: imgee

The same, in ``imgee``:

.. py:function:: text_md(markdown_text, config_override=None) -> None

   :param str markdown_text: Markdown text
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)

   Render Markdown at the cursor: as :func:`markdown.text`.

.. py:function:: text_markdown(markdown_text, config_override=None) -> None

   :param str markdown_text: Markdown text
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)

   As :func:`text_md`.

.. py:function:: text_wrapped_md(markdown_text, config_override=None) -> None

   :param str markdown_text: Markdown text
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)

   Render Markdown, wrapped at the window's edge: as :func:`markdown.text_wrapped`.

.. py:function:: text_wrapped_markdown(markdown_text, config_override=None) -> None

   :param str markdown_text: Markdown text
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)

   As :func:`text_wrapped_md`.

.. py:function:: button_md(label, size=None, tooltip_markdown="", tooltip_wrap_width=400.0, tooltip_allowed=True) -> bool
                 button_md(label, tooltip_markdown, tooltip_wrap_width=400.0, tooltip_allowed=True, size=None) -> bool

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :param str tooltip_markdown: Markdown tooltip (empty: none)
   :param float tooltip_wrap_width: Tooltip wrap width in pixels
   :param bool tooltip_allowed: False: no tooltip this frame
   :return: bool

   As :func:`markdown.button`.

.. py:function:: button_markdown(label, size=None, tooltip_markdown="", tooltip_wrap_width=400.0, tooltip_allowed=True) -> bool
                 button_markdown(label, tooltip_markdown, tooltip_wrap_width=400.0, tooltip_allowed=True, size=None) -> bool

   :param str label: Label (text after ``##`` is not shown, as in ImGui)
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :param str tooltip_markdown: Markdown tooltip (empty: none)
   :param float tooltip_wrap_width: Tooltip wrap width in pixels
   :param bool tooltip_allowed: False: no tooltip this frame
   :return: bool

   As :func:`markdown.button`.

.. py:function:: calc_markdown_size(markdown_text, wrap_width=0.0, font_scale=0.0, config_override=None) -> imgui.ImVec2

   :param str markdown_text: Markdown text
   :param float wrap_width: Wrap width in pixels (0: no wrapping)
   :param float font_scale: Font scale (0: the current one)
   :param MarkdownConfig | None config_override: Configuration for this call (None: the default)
   :return: :class:`imgui.ImVec2`

   As :func:`markdown.calc_markdown_size`.

.. py:function:: delayed_tooltip_md(markdown_text, wrap_width=400.0, delay_frames=30, is_allowed=True) -> bool
                 delayed_tooltip_md(id, markdown_text, wrap_width=400.0, delay_frames=30, is_allowed=True) -> bool

   :param str markdown_text: Markdown text
   :param float wrap_width: Tooltip wrap width in pixels
   :param int delay_frames: Frames the mouse rests before the tooltip shows
   :param bool is_allowed: False: no tooltip this frame
   :param int id: Item id: an ``int`` ImGuiID (``imgui.get_id(...)``)
   :return: bool

   As :func:`markdown.delayed_tooltip_md`.


Custom Tags
-----------

Register tags once, for example in ``XPluginStart`` or before your window first draws; they are then available in
all Markdown and styled text, in every window.

.. py:function:: register_markdown_style_tag(tag_name, default_style_params) -> None

   :param str tag_name: Tag name: ``<name>...</name>`` in Markdown
   :param str default_style_params: Style words: colors (``red``, ``#ff8800``), ``bold``, ``italic``, ``mono``, ``bg=...``, ...

   Add a style tag: ``<name>text</name>`` draws *text* with the given style, e.g.
   ``imgee.register_markdown_style_tag("alert", "#ff4444 bold")``.

   Alias:

   .. py:function:: markdown.register_style_tag(...)

.. py:function:: register_markdown_tag_alias(tag_name, format_template) -> None

   :param str tag_name: Tag name: ``<name>...</name>`` in Markdown
   :param str format_template: Markdown in which ``%s`` is replaced by the tag's text

   Add a tag which expands to Markdown: ``%s`` in *format_template* is replaced by the tag's text, e.g.
   ``imgee.register_markdown_tag_alias("cam", "<style green bold mono>%s</style>")``.

   Alias:

   .. py:function:: markdown.register_tag_alias(...)

.. py:function:: register_markdown_tag(tag_name, callback) -> None

   :param str tag_name: Tag name: ``<name>...</name>`` in Markdown
   :param Callable[[str, str], None] callback: Called with ``(inner_text, param)`` while rendering

   Add a custom inline tag: while Markdown renders, ``<name param>inner text</name>`` calls
   ``callback(inner_text, param)``, which draws with ``imgui`` / ``imgee`` calls::

     def unit(text, param):
         imgee.styled_text(f"<pill #3498db>{text}</pill> <small>{param or 'UNITS'}</small>")
     imgee.register_markdown_tag("unit", unit)          # <unit ft>35000</unit>

   Errors in the callback are logged, never raised through ImGee. Tags are global: one registration serves every window.

.. py:function:: register_markdown_widget(tag_name, callback) -> None

   :param str tag_name: Tag name: ``<name>...</name>`` in Markdown
   :param Callable[[str, str], None] callback: Called with ``(inner_text, param)`` while rendering

   As :func:`register_markdown_tag`.

.. py:currentmodule:: imgee.markdown

.. py:function:: register_tag(tag_name, callback) -> None

   :param str tag_name: Tag name: ``<name>...</name>`` in Markdown
   :param Callable[[str, str], None] callback: Called with ``(inner_text, param)`` while rendering

   As :func:`~imgee.register_markdown_tag`.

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
  imgee.markdown.text_wrapped("![Our logo](logo)\n\nWelcome!")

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

.. py:function:: image_named(name, size=None, uv0=(0.0, 0.0), uv1=(1.0, 1.0), tint_col=(1.0, 1.0, 1.0, 1.0), border_col=(0.0, 0.0, 0.0, 0.0)) -> None

   :param str name: Name of a registered memory image
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :param imgui.ImVec2 uv0: Texture coordinate of the top left corner
   :param imgui.ImVec2 uv1: Texture coordinate of the bottom right corner
   :param Color tint_col: Tint color
   :param Color border_col: Border color (transparent: none)

   Draw a registered memory image (see :func:`register_memory_image`), like ``imgui.image()``.


Lightbox and Clipboard
----------------------

.. py:function:: is_markdown_lightbox_open() -> bool

   :return: bool

   True while a Markdown image is shown enlarged (its lightbox is open) this frame.


Configuration
-------------

.. py:class:: MarkdownConfig()

   Markdown rendering options, for the functions taking *config_override*. Without one, a window's Markdown uses its
   own default configuration, whose fonts come from the window's font roles (see :func:`set_font_role`). Note that a
   new ``MarkdownConfig()`` has no fonts: bold, italic and headings then use the body font.

   .. py:attribute:: show_code_copy_button
      :type: bool

   .. py:attribute:: enable_table_tooltips
      :type: bool

   .. py:attribute:: tab_size
      :type: int

   .. py:attribute:: link_icon
      :type: str | None

   .. py:attribute:: emphasis_chars
      :type: str | None

   .. py:attribute:: underline_with_underscores
      :type: bool

   .. py:attribute:: bullet_spacing
      :type: float

   .. py:attribute:: wrap_width
      :type: float

   .. py:attribute:: table_flags
      :type: int

   .. py:attribute:: base_dir
      :type: str | None

   .. py:attribute:: show_image_captions
      :type: bool

   .. py:attribute:: enable_image_lightbox
      :type: bool

   .. py:attribute:: default_markdown_code_block_preview
      :type: bool

Markdown Enumerations
---------------------

ImGee's Markdown types, for reference: no ``imgee`` function takes or returns them at present.

.. py:class:: MarkdownImageAlign

   How a Markdown image is placed across the line (left, centered, right; ``none``: inline).

   .. py:attribute:: none
      :value: 0

   .. py:attribute:: left
      :value: 1

   .. py:attribute:: center
      :value: 2

   .. py:attribute:: right
      :value: 3

.. py:class:: MarkdownImageFloat

   Whether a Markdown image floats, with text wrapping beside it (``none``: no wrapping).

   .. py:attribute:: none
      :value: 0

   .. py:attribute:: left
      :value: 1

   .. py:attribute:: right
      :value: 2

.. py:class:: MarkdownFormatType

   The kind of Markdown element being drawn: plain text, a heading, a list, a link, emphasis or a code block.

   .. py:attribute:: normal_text
      :value: 0

   .. py:attribute:: heading
      :value: 1

   .. py:attribute:: unordered_list
      :value: 2

   .. py:attribute:: ordered_list
      :value: 3

   .. py:attribute:: link
      :value: 4

   .. py:attribute:: emphasis
      :value: 5

   .. py:attribute:: code_block
      :value: 6

.. py:class:: TableColumnAlign

   The alignment of a Markdown table column (from ``:--``, ``:-:`` and ``--:`` in its separator row).

   .. py:attribute:: left
      :value: 0

   .. py:attribute:: center
      :value: 1

   .. py:attribute:: right
      :value: 2
