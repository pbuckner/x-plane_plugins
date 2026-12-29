ImGee Viewer
============

.. py:currentmodule:: imgee

To use::

  import imgee

* A **zoomable viewport**: a region (:func:`zoomed_viewport`) whose content can be zoomed, while everything around it stays at normal size.
  Often used with linked zooming controls (:func:`zoom_viewport_controls`)::

    def enable(self):
        self.state = imgee.ZoomableViewportState()
        self.state.border = True

    def draw(self, windowID, refCon):
        imgee.zoom_viewport_controls(self.state)
        with imgee.zoomed_viewport("viewport", self.state) as visible:
            if visible:
                imgui.text("Hello")

  .. image:: /images/imgee_zoom_viewport.gif
             
* A **document viewer**: a complete viewer for a Markdown document -- a user manual, release notes -- with a
  toolbar, section jumps, search, zoom and themes::

    def enable(self):
        self.state = imgee.DocumentViewerState()
        self.document = "Hello World"

    def draw(self, windowID, refCon):
        imgee.document_viewer("viewport", self.document, self.state)

  .. image:: /images/imgee_document_viewer.gif

Both keep state from frame to frame in an object *you create once* outside of the draw() callback, and
pass in every frame.

Zoomable Viewport
-----------------

.. py:function:: zoomed_viewport(str_id, state, size=None, window_flags=imgui.WindowFlags_.horizontal_scrollbar, parent_scale=1.0)

   :param str str_id: Unique id
   :param ZoomableViewportState state: State object, kept by you between frames
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :param imgui.WindowFlags\_ window_flags: flags for the child region
   :param float parent_scale: Zoom of an enclosing zoomed region, if any

   :return: a context manager giving True if any of the region is visible

   A Context Manager which begins a scrolling region whose content is zoomed by information
   contained within a pre-allocated ``state`` (e.g, allocated outside the frame's draw() routine).
   Everything outside the Viewport stays at 1.0x. See example at top of page.

   This wraps :func:`begin_zoomed_viewport` with :func:`end_zoomed_viewport`:

   .. py:function:: begin_zoomed_viewport(str_id, state, size=None, window_flags=imgui.WindowFlags_.horizontal_scrollbar, parent_scale=1.0) -> bool
   
      :param str str_id: Unique id
      :param ZoomableViewportState state: State object, kept by you between frames
      :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
      :param int window_flags: ImGui window flags of the child region
      :param float parent_scale: Zoom of an enclosing zoomed region, if any
      :return: bool: True if any of the region is visible
   
      Begin a scrolling region whose content is zoomed by ``state.zoom``, while everything outside it stays at 1.0x.
      Always call :func:`end_zoomed_viewport`, whatever this returns, as with ``imgui.begin_child``::
   
        self.zoom = imgee.ZoomableViewportState()
        imgee.zoom_viewport_controls(self.zoom)                 # [-] 100% [+]
        if imgee.begin_zoomed_viewport("##body", self.zoom, (0, 200)):
            imgee.markdown.text(BRIEFING)
        imgee.end_zoomed_viewport(self.zoom)
   
      :func:`zoomed_viewport` does this for you.
   
   .. py:function:: end_zoomed_viewport(state=None) -> None
   
      :param ZoomableViewportState | None state: The state given to :func:`begin_zoomed_viewport`
   
      End the region. Call it whatever :func:`begin_zoomed_viewport` returned.
   

.. py:function:: zoom_viewport_controls(state, id_suffix="##imgee_zoom_ctrl") -> bool

   :param ZoomableViewportState state: State object, kept by you between frames
   :param str id_suffix: Id suffix, for several sets of controls
   :return: bool: True if the zoom changed

   Draw ``[-] 100% [+]`` zoom controls for *state*. Clicking the percentage toggles between the default zoom and the last one.

.. py:function:: set_viewport_zoom(state, target_zoom) -> bool

   :param ZoomableViewportState state: State object, kept by you between frames
   :param float target_zoom: New zoom (clamped to *min_zoom* .. *max_zoom*)
   :return: bool: True if the zoom changed

   Set the zoom of *state*.

.. py:function:: step_viewport_zoom(state, delta) -> bool

   :param ZoomableViewportState state: State object, kept by you between frames
   :param float delta: Added to the zoom: 0.1 zooms in by 10%, -0.1 out
   :return: bool: True if the zoom changed

   Change the zoom of *state* by *delta*. For the same step as the ``-`` and ``+`` buttons, use ``state.button_step``.

.. py:function:: reset_viewport_zoom(state, allow_undo_toggle=False) -> bool

   :param ZoomableViewportState state: State object, kept by you between frames
   :param bool allow_undo_toggle: True: at the default, go back to the previous zoom
   :return: bool: True if the zoom changed

   Back to ``state.default_zoom``.


.. py:class:: ZoomableViewportState()

   The state of a zoomed region (:func:`begin_zoomed_viewport`): create one, keep it, and pass it every frame. Change
   its fields to configure it::

     self.zoom = imgee.ZoomableViewportState()
     self.zoom.default_zoom = 1.25
     self.zoom.enable_ctrl_wheel = True

   .. py:attribute:: zoom
      :type: float

      The current zoom: 1.0 is 100%.

   .. py:attribute:: default_zoom
      :type: float

      The zoom :func:`reset_viewport_zoom` returns to (default 1.0).

   .. py:attribute:: last_zoom
      :type: float

      The zoom before the last reset, which the A/B toggle goes back to.

   .. py:attribute:: min_zoom
      :type: float

      Default 0.5.

   .. py:attribute:: max_zoom
      :type: float

      Default 2.5.

   .. py:attribute:: wheel_step
      :type: float

      Zoom change per mouse-wheel notch, over the percentage of :func:`zoom_viewport_controls`, or over the region with
      :kbd:`Ctrl` (see *enable_ctrl_wheel*). Default 0.05.

   .. py:attribute:: button_step
      :type: float

      Zoom change per click of the ``-`` and ``+`` buttons (default 0.1).

   .. py:attribute:: enable_ctrl_wheel
      :type: bool

      True: :kbd:`Ctrl` + mouse wheel over the region zooms it.

   .. py:attribute:: preserve_scroll_on_zoom
      :type: bool

      True (default): keep the same part of the content in view when the zoom or the width changes.

   .. py:attribute:: border
      :type: bool

      True: draw a border around the region.

   .. py:attribute:: content_padding
      :type: imgui.ImVec2

      Space inside the region. Default (-1, -1): none, or the style's window padding with *border*.


Document Viewer
---------------

The viewer shows:

* a title, and zoom controls (50% to 250%), which stay at normal size while the document zooms
* a pulldown of the document's sections (its ``#``, ``##`` and ``###`` headings), to jump to one, and a button
  back to the top and another jump back again to where you were reading
* links to sections within the document: ``[Installation](#installation)``
* in-document search, with next / previous buttons, match count and option for case-sensitive matching
* window opacity, and a theme picker

Images in the document may be registered images (see :doc:`imgee_images`), image files on the user's computer (relative
to :attr:`DocumentViewerConfig.base_dir`), or images from the web::

  ![Alt text](pentagon)
  <img pentagon>
  <img src="pentagon">

Each of the above syntax opens "pentagon": If that name has been registered as a memory image using :func:`register_memory_image`, it is loaded and displayed.
If "pentagon" is *not registered*, but exists as a file under :attr:`DocumentViewerConfig.base_dir` *and* this config object is passed
as a parameter to :func:`document_viewer`, the file will be loaded. (Additionally, the subfolder ``images`` is searched under the ``base_dir``.)

Similarly, you can load:

.. rst-class:: compact

* absolute pathname images from the local filesystem::

  ![](/Users/pbuckner/images/logo.png)

* from the web::

  ![](https://maps.avnwx.com/images/logo.png)

The ``file://`` protocol is not supported.

Loading from file or from the web are not supported using simple
markdown (e.g., :func:`markdown.text`) or styled text (:func:`styled_text`): only :func:`document_viewer` supports these types of images.

.. py:function:: document_viewer(str_id, text, state, config=None, size=None) -> bool

   :param str str_id: Unique id
   :param str text: Markdown text
   :param DocumentViewerState state: State object, kept by you between frames
   :param DocumentViewerConfig | None config: Viewer configuration (None: the default)
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: all of the window; 0 on one axis: all the space left)
   :return: bool: ``state.is_open``: False once the user has closed the viewer

   A complete Markdown document reader -- table of contents, find, zoom, themes and
   opacity -- for one frame. Call it every frame with the same *state*::

     self.doc = imgee.DocumentViewerState()
     self.cfg = imgee.DocumentViewerConfig()
     self.cfg.title = "Flight Manual"
     ...
     imgee.document_viewer("##manual", text, self.doc, self.cfg)

   Returns False once the user closes it (with its close button, when shown) -- ``state.is_open``. It does not hide
   itself: stop calling it, and set ``state.is_open = True`` before showing it again::

     if self.doc.is_open:
         imgee.document_viewer("##manual", text, self.doc, self.cfg)

   Web images are downloaded in the background, so
   opening a document contacts the servers its images are on.

.. py:function:: jump_to_document_heading(state, toc_index) -> bool

   :param DocumentViewerState state: State object, kept by you between frames
   :param int toc_index: Index into ``state.toc``
   :return: bool: False if there is no such heading

   Scroll the viewer to a heading of ``state.toc`` (on its next frame).

.. py:function:: jump_to_document_anchor(state, anchor_or_slug) -> bool

   :param DocumentViewerState state: State object, kept by you between frames
   :param str anchor_or_slug: Heading slug, with or without ``#``
   :return: bool: False only if the slug is empty: an unknown one is looked for on the next frame, then forgotten

   Scroll the viewer to a heading by its slug.

   A slug is a simplified form of a heading's text, used for linking. It's the part after # in a link such as ``[Getting started](#getting-started)``.
   GitHub's Markdown does the same thing. To make one, ImGee lowercases the heading, turns spaces into hyphens, and drops punctuation and formatting:

   .. list-table::
      :header-rows: 1
      :widths: 50 50

      * - Heading
        - Slug
      * - ``## Installation``
        - ``installation``
      * - ``## Getting Started``
        - ``getting-started``
      * - ``## What's New?``
        - ``whats-new``
      * - ``## Step 2: Set the Flaps``
        - ``step-2-set-the-flaps``
      * - a second ``## Notes``
        - ``notes-1``

   These all go to the same place::

     imgee.jump_to_document_anchor(self.doc, "getting-started")
     imgee.jump_to_document_anchor(self.doc, "#getting-started")
     imgee.jump_to_document_anchor(self.doc, "Getting Started")

.. py:function:: open_document_search(state, query=None) -> None

   :param DocumentViewerState state: State object, kept by you between frames
   :param str | None query: Text to find (None: the last text searched for)

   Open the viewer's Find bar, and go to the first match of *query*::

     imgee.open_document_search(self.doc, "flaps")

   Raises ``ValueError`` if *query* is too long: more than 127 bytes, as UTF-8.

.. py:function:: close_document_search(state) -> None

   :param DocumentViewerState state: State object, kept by you between frames

   Close the viewer's Find bar.

.. py:function:: step_document_search_match(state, delta) -> bool

   :param DocumentViewerState state: State object, kept by you between frames
   :param int delta: +1: next match; -1: previous match
   :return: bool: False if there are no matches

   Go to the next or previous match of the Find bar.

.. py:function:: toggle_document_scroll_reset(state) -> bool

   :param DocumentViewerState state: State object, kept by you between frames
   :return: bool: False if there is nothing to do

   Toggle between the top of the document and the saved reading position.

.. py:function:: apply_document_viewer_theme(theme_index, transparent_hud=False, window_opacity=0.80, dst=None) -> None

   :param int theme_index: Theme: :class:`DocumentViewerTheme_`
   :param bool transparent_hud: True: a see-through window background
   :param float window_opacity: Window background opacity, 0.1 to 1.0 (with *transparent_hud*)
   :param Style | None dst: Style to change (None: the current one)

   Apply one of the viewer's themes to a style (the current window's by default).

.. py:function:: parse_markdown_toc(markdown, max_heading_level=3) -> tuple[list[DocumentTocEntry], str]

   :param str markdown: Markdown text
   :param int max_heading_level: Deepest heading level included
   :return: [toc: list[DocumentTocEntry], first_h1: str]

   The headings of *markdown* (a list of :class:`DocumentTocEntry`) and its first level-1 heading.

.. py:function:: make_markdown_heading_slug(text) -> str

   :param str text: Text
   :return: str

   The anchor slug of a heading, as Markdown links use it: ``'Getting Started'`` becomes ``'getting-started'``.

.. py:class:: DocumentViewerState()

   The state of a document viewer (:func:`document_viewer`): create one per document, keep it, and pass it every
   frame. Its fields are also the viewer's current settings, which you may read or change.

   To open a document where the reader left off, save *last_scroll_y*, and later give it to a new state as
   *pending_raw_scroll_y*::

     position = self.doc.last_scroll_y               # save this, for example in your preferences file
     ...
     self.doc = imgee.DocumentViewerState()
     self.doc.pending_raw_scroll_y = position

   The position is in pixels, so it is only the same place at the same zoom and window width.

   .. py:attribute:: viewport
      :type: ZoomableViewportState

      The document's zoom: a :class:`ZoomableViewportState`.

   .. py:attribute:: theme_index
      :type: int

      The viewer's theme: :class:`DocumentViewerTheme_`.
      The viewer applies it only when the user picks a theme: to start with one, call
      :func:`apply_document_viewer_theme` too.

   .. py:attribute:: transparent_hud
      :type: bool

      True: a transparent background.

   .. py:attribute:: window_opacity
      :type: float

      Opacity of the background, 0.1 to 1.0 (with *transparent_hud*).

   .. py:attribute:: dynamic_cursors_enabled
      :type: bool

      True (default): the toolbar changes the mouse cursor (a hand over buttons, ...). Set by the cursor button: see
      *show_cursor_toggle*.

   .. py:attribute:: is_open
      :type: bool

      False once the user closes the viewer. The viewer only sets it: see :func:`document_viewer`.

   .. py:attribute:: toc
      :type: list[DocumentTocEntry]

      The document's headings, as of the last frame: a list of :class:`DocumentTocEntry`.

   .. py:attribute:: active_toc_index
      :type: int

      The section being read: an index into *toc*. To go to another, use :func:`jump_to_document_heading`.

   .. py:attribute:: last_scroll_y
      :type: float

      The current scroll position, in pixels.

   .. py:attribute:: saved_scroll_y
      :type: float

      The reading position :func:`toggle_document_scroll_reset` goes back to.

   .. py:attribute:: pending_raw_scroll_y
      :type: float

      Set it to scroll to this position on the next frame; it is then -1 again.

   .. py:attribute:: search_open
      :type: bool

      True while the Find bar is shown. To change it: :func:`open_document_search`, :func:`close_document_search`.

   .. py:attribute:: search_case_sensitive
      :type: bool

      True: upper and lower case must match (the ``Aa`` button of the Find bar).

   .. py:attribute:: search_match_count
      :type: int

      The number of matches.

   .. py:attribute:: search_active_index
      :type: int

      The current match, from 0. To go to another, use :func:`step_document_search_match`.


.. py:class:: DocumentViewerConfig()

   The viewer's options: what it shows, and what happens when its buttons are used. Create one, set what you need,
   and pass it with the state::

     cfg = imgee.DocumentViewerConfig()
     cfg.title = "User Manual"
     cfg.show_close_button = True
     cfg.on_close_requested = lambda: self.win.setVisible(False)

   The ``show_...`` options show (True) or hide (False) parts of the viewer. The ``on_...`` options are Python
   callables, called when the user uses the matching control; errors in them are logged.

   .. py:attribute:: title
      :type: str | None

      Title in the header; *medium_title* and *compact_title* are used when the window is narrow. None: the document's
      first ``#`` heading.

   .. py:attribute:: medium_title
      :type: str | None

      None: *title*, shortened.

   .. py:attribute:: compact_title
      :type: str | None

      None: *title*, shortened.

   .. py:attribute:: show_title_icon
      :type: bool

      True (default): a book icon beside the title.

   .. py:attribute:: base_dir
      :type: str | None

      Folder of the document's images, when they are given by relative paths; its ``images`` folder is searched too.

   .. py:attribute:: external_pdf_path
      :type: str | None

      Path or URL of a PDF version of the document: adds a PDF button, which opens it.

   .. py:attribute:: enable_image_lightbox
      :type: bool

      True: clicking an image enlarges it.

   .. py:attribute:: show_image_captions
      :type: bool

      True: images show their *alt* text as a caption.

   .. py:attribute:: enable_table_tooltips
      :type: bool

      True (default): tooltips on table headings, about sorting and resizing.

   .. py:attribute:: max_toc_heading_level
      :type: int

      Deepest heading level listed in the sections pulldown.

   .. py:attribute:: toc_width
      :type: float

      Width of the sections pulldown.

   .. py:attribute:: parent_zoom
      :type: float

      Zoom of the toolbar and footer. 0 (default): automatic -- the zoom of the region the viewer is in, when *size* is
      given, else 1.0.

   .. py:attribute:: scale_row2_with_zoom
      :type: bool

      True: the second toolbar row is zoomed with the document. Default False.

   .. py:attribute:: show_header_row1
      :type: bool

      The first toolbar row: zoom, title, and the window buttons below.

   .. py:attribute:: show_title
      :type: bool

      The title and its icon.

   .. py:attribute:: zoom_commit_delay_sec
      :type: float

      How long the zoom must stay unchanged before *on_zoom_changed* is called, in seconds (default 0.325). 0: at once.

   .. py:attribute:: show_header_row2
      :type: bool

      The second toolbar row: sections, find, opacity and theme.

   .. py:attribute:: show_scroll_reset_button
      :type: bool

      The button to the top of the document, and back: see :func:`toggle_document_scroll_reset`.

   .. py:attribute:: show_search_button
      :type: bool

      The button that opens and closes the Find bar.

   .. py:attribute:: enable_search_shortcut
      :type: bool

      True: :kbd:`Ctrl+F` (:kbd:`Cmd+F`) opens the search bar while the viewer is focused. Off by default, so the key reaches X-Plane.

   .. py:attribute:: show_opacity_controls
      :type: bool

      The Glass switch and the opacity slider. They change the background of the whole window.

   .. py:attribute:: show_theme_picker
      :type: bool

      The theme pulldown. It changes the style of the whole window.

   .. py:attribute:: show_footer
      :type: bool

      The line below the document: *footer_hint*, or the current section.

   .. py:attribute:: show_footer_close_button
      :type: bool

      A Close button in the footer. Default False.

   .. py:attribute:: footer_hint
      :type: str | None

      Text of the footer (None: the current section).

   .. py:attribute:: show_fit_button
      :type: bool

      A Fit button, to resize the window to the zoom: do that in *on_fit_requested*. Default False.

   .. py:attribute:: show_cursor_toggle
      :type: bool

      A button that turns *dynamic_cursors_enabled* on and off. Default False.

   .. py:attribute:: show_pop_out_button
      :type: bool

      A pop-out / pop-in button: move the window in *on_pop_out_toggled*. Default False.

   .. py:attribute:: show_vr_button
      :type: bool

      A VR button, unless *is_in_vr*: move the window in *on_vr_requested*. Default False.

   .. py:attribute:: show_close_button
      :type: bool

      A close button at the right of the first row. Default False.

   .. py:attribute:: show_reload_button
      :type: bool

      A reload button beside the sections: read the document again in *on_reload_requested*. Default False.

   .. py:attribute:: is_popped_out
      :type: bool

      Tell the viewer its window is popped out: the button then offers pop-in, and the opacity slider is named Saturation.

   .. py:attribute:: is_in_vr
      :type: bool

      Tell the viewer its window is in VR: the pop-out button then offers pop-in, and the VR button is hidden.

   .. py:attribute:: on_zoom_changed
      :type: Callable[[float, float], None] | None

      Called with ``(old_zoom, new_zoom)``.

   .. py:attribute:: on_fit_requested
      :type: Callable[[float], None] | None

      Called with the current zoom when the Fit button is clicked.

   .. py:attribute:: on_cursor_toggled
      :type: Callable[[bool], None] | None

      Called with the new *dynamic_cursors_enabled*.

   .. py:attribute:: on_pop_out_toggled
      :type: Callable[[bool], None] | None

      Called with True to pop the window out, False to bring it back.

   .. py:attribute:: on_vr_requested
      :type: Callable[[], None] | None

      Called when the VR button is clicked.

   .. py:attribute:: on_close_requested
      :type: Callable[[], None] | None

      Called (no arguments) when a close button is clicked.

   .. py:attribute:: on_reload_requested
      :type: Callable[[], None] | None

      Called when the reload button is clicked.

   .. py:attribute:: on_transparency_toggled
      :type: Callable[[bool], None] | None

      Called with the new *transparent_hud* when the Glass switch is clicked.

   .. py:attribute:: on_opacity_changed
      :type: Callable[[float], None] | None

      Called with the new *window_opacity*.

   .. py:attribute:: on_theme_changed
      :type: Callable[[int], None] | None

      Called with the new theme index.


.. py:class:: DocumentTocEntry()

   One heading of a document (:attr:`DocumentViewerState.toc`, :func:`parse_markdown_toc`).

   .. py:attribute:: level
      :type: int

      1 for ``#``, 2 for ``##``, ...

   .. py:attribute:: title
      :type: str

      The heading's text, without Markdown.

   .. py:attribute:: display_label
      :type: str

      The title as listed in the sections pulldown: indented by level.

   .. py:attribute:: slug
      :type: str

      The heading's name in links, as ``#slug``: see :func:`make_markdown_heading_slug`. A repeated heading gets ``-1``, ``-2``, ...

   .. py:attribute:: byte_offset
      :type: int

      Where the heading starts in the document, in bytes of UTF-8.

   .. py:attribute:: content_y
      :type: float

      Where the heading is in the viewer, in pixels (-1 until it is drawn).


.. py:class:: DocumentViewerTheme_

   The document viewer's themes: *light* is Paper Light, and *count* is the number of themes.

   .. py:attribute:: charcoal
      :value: 0

   .. py:attribute:: rusty
      :value: 1

   .. py:attribute:: dark
      :value: 2

   .. py:attribute:: classic
      :value: 3

   .. py:attribute:: light
      :value: 4

   .. py:attribute:: count
      :value: 5

