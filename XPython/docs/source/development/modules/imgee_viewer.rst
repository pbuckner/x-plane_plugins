ImGee Viewer
============

.. py:currentmodule:: imgee

To use::

  import imgee

* A **zoomable viewport**: a region whose content can be zoomed, while everything around it stays at normal size
  (``extensions/Viewport``).

* A **document viewer**: a complete viewer for a Markdown document -- a user manual, release notes -- with a
  toolbar, section jumps, search, zoom and themes (``extensions/DocViewer``).

Both keep state from frame to frame in an object you create once (for example in your plugin's ``__init__``) and
pass in every frame from the draw callback.

Zoomable Viewport
-----------------

.. py:function:: begin_zoomed_viewport(str_id, state, size=None, window_flags=imgui.WindowFlags_.horizontal_scrollbar, parent_scale=1.0) -> bool

   :param str str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :param ZoomableViewportState state: State object, kept by you between frames
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :param int window_flags: ImGui window flags of the child region
   :param float parent_scale: Zoom of an enclosing zoomed region, if any
   :return: bool

   Begin a scrolling region whose content is zoomed by ``state.zoom``, while everything outside it stays at 1.0x.
   Always call :func:`end_zoomed_viewport`, whatever this returns, as with ``imgui.begin_child``::

     imgee.zoom_viewport_controls(self.zoom)                 # [-] 100% [+]
     if imgee.begin_zoomed_viewport("##body", self.zoom, (0, 200)):
         imgee.markdown.text_wrapped(BRIEFING)
     imgee.end_zoomed_viewport(self.zoom)


.. py:function:: end_zoomed_viewport(state=None) -> None

   :param ZoomableViewportState | None state: The state given to :func:`begin_zoomed_viewport`

   End the region. Call it whatever :func:`begin_zoomed_viewport` returned.

.. py:function:: zoom_viewport_controls(state, id_suffix="##imgee_zoom_ctrl") -> bool

   :param ZoomableViewportState state: State object, kept by you between frames
   :param str id_suffix: Id suffix, for several sets of controls
   :return: bool

   Draw ``[-] 100% [+]`` zoom controls for *state*. Clicking the percentage toggles between the default zoom and the last one.

.. py:function:: set_viewport_zoom(state, target_zoom) -> bool

   :param ZoomableViewportState state: State object, kept by you between frames
   :param float target_zoom: New zoom (clamped to *min_zoom* .. *max_zoom*)
   :return: bool

   Set the zoom of *state*.

.. py:function:: step_viewport_zoom(state, delta) -> bool

   :param ZoomableViewportState state: State object, kept by you between frames
   :param float delta: Steps to zoom in (positive) or out (negative)
   :return: bool

   Zoom in or out by steps of ``state.button_step``.

.. py:function:: reset_viewport_zoom(state, allow_undo_toggle=False) -> bool

   :param ZoomableViewportState state: State object, kept by you between frames
   :param bool allow_undo_toggle: True: at the default, go back to the previous zoom
   :return: bool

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

      The previous zoom, for the A/B toggle.

   .. py:attribute:: min_zoom
      :type: float

      Default 0.5.

   .. py:attribute:: max_zoom
      :type: float

      Default 2.5.

   .. py:attribute:: wheel_step
      :type: float

      Zoom change per mouse-wheel notch, with :kbd:`Ctrl` (see *enable_ctrl_wheel*).

   .. py:attribute:: button_step
      :type: float

      Zoom change per click of the ``-`` and ``+`` buttons (default 0.1).

   .. py:attribute:: enable_ctrl_wheel
      :type: bool

      True: :kbd:`Ctrl` + mouse wheel over the region zooms it.

   .. py:attribute:: preserve_scroll_on_zoom
      :type: bool

   .. py:attribute:: border
      :type: bool

      True: draw a border around the region.

   .. py:attribute:: content_padding
      :type: imgui.ImVec2

      Space inside the region (-1: the style's window padding).


Document Viewer
---------------

The viewer shows:

* a title, and zoom controls (50% to 250%), which stay at normal size while the document zooms
* a pulldown of the document's sections (its ``#``, ``##`` and ``###`` headings), to jump to one, and a button
  back to the top -- and back again to where you were reading
* links to sections within the document: ``[Installation](#installation)``
* in-document search, with a match count and next / previous
* window opacity, and a theme picker

Images in the document are registered memory images (see :doc:`imgee_markdown`).

.. py:function:: document_viewer(str_id, markdown_text, state, config=None, size=None) -> bool
                 document_viewer(str_id, markdown_text, config=None, size=None) -> bool

   :param str str_id: Unique id: a ``str``, or an ``int`` ImGuiID where allowed
   :param str markdown_text: Markdown text
   :param DocumentViewerState state: State object, kept by you between frames
   :param DocumentViewerConfig | None config: Tooltip configuration (None: the default)
   :param imgui.ImVec2 | None size: Size in pixels, :class:`imgui.ImVec2` or ``(w, h)`` (None: the widget decides; 0 on one axis: that axis only)
   :return: bool

   A complete Markdown document reader -- table of contents, find (:kbd:`Ctrl+F` / :kbd:`Cmd+F`), zoom, themes and
   opacity -- for one frame. Call it every frame with the same *state*::

     self.doc = imgee.DocumentViewerState()
     self.cfg = imgee.DocumentViewerConfig()
     self.cfg.title = "Flight Manual"
     ...
     imgee.document_viewer("##manual", text, self.doc, self.cfg)

   The second form keeps the state for you, but in one table shared by every window and never freed: pass your own
   :class:`DocumentViewerState`.

   Returns False once the user closes it (with its close button, when shown) -- ``state.is_open``.

   Images in the document are shown if they are registered (:func:`register_memory_image`), files -- relative to
   ``config.base_dir`` -- or on the web (``http://``, ``https://``). Web images are downloaded in the background, so
   opening a document contacts the servers its images are on. Elsewhere, Markdown (:func:`markdown.text`) shows registered
   images only.

.. py:function:: jump_to_document_heading(state, toc_index) -> bool

   :param DocumentViewerState state: State object, kept by you between frames
   :param int toc_index: Index into ``state.toc``
   :return: bool

   Scroll the viewer to a heading of ``state.toc`` (on its next frame).

.. py:function:: jump_to_document_anchor(state, anchor_or_slug) -> bool

   :param DocumentViewerState state: State object, kept by you between frames
   :param str anchor_or_slug: Heading slug, with or without ``#``
   :return: bool

   Scroll the viewer to a heading by its slug.

.. py:function:: open_document_search(state) -> None

   :param DocumentViewerState state: State object, kept by you between frames

   Open the viewer's Find bar.

.. py:function:: close_document_search(state) -> None

   :param DocumentViewerState state: State object, kept by you between frames

   Close the viewer's Find bar.

.. py:function:: step_document_search_match(state, delta) -> bool

   :param DocumentViewerState state: State object, kept by you between frames
   :param int delta: +1: next match; -1: previous match
   :return: bool

   Go to the next or previous match of the Find bar.

.. py:function:: toggle_document_scroll_reset(state) -> bool

   :param DocumentViewerState state: State object, kept by you between frames
   :return: bool

   Toggle between the top of the document and the saved reading position.

.. py:function:: apply_document_viewer_theme(theme_index, transparent_hud=False, window_opacity=0.80, dst=None) -> None

   :param int theme_index: Theme: :class:`DocumentViewerTheme_`
   :param bool transparent_hud: True: a see-through window background
   :param float window_opacity: Window background opacity, 0.0 to 1.0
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

   .. py:attribute:: viewport
      :type: ZoomableViewportState

      The document's zoom: a :class:`ZoomableViewportState`.

   .. py:attribute:: theme_index
      :type: int

      The viewer's theme: :class:`DocumentViewerTheme_`.

   .. py:attribute:: transparent_hud
      :type: bool

      True: a transparent background.

   .. py:attribute:: window_opacity
      :type: float

      Opacity of the background, 0.0 to 1.0.

   .. py:attribute:: prev_window_opacity
      :type: float

   .. py:attribute:: dynamic_cursors_enabled
      :type: bool

   .. py:attribute:: is_open
      :type: bool

      False once the user closes the viewer; set True to show it again.

   .. py:attribute:: toc
      :type: list[DocumentTocEntry]

      The document's headings, as of the last frame: a list of :class:`DocumentTocEntry`.

   .. py:attribute:: active_toc_index
      :type: int

   .. py:attribute:: pending_scroll_toc_index
      :type: int

   .. py:attribute:: pending_anchor_slug
      :type: str

   .. py:attribute:: last_scroll_y
      :type: float

   .. py:attribute:: saved_scroll_y
      :type: float

   .. py:attribute:: pending_raw_scroll_y
      :type: float

   .. py:attribute:: search_open
      :type: bool

   .. py:attribute:: search_case_sensitive
      :type: bool

   .. py:attribute:: search_match_count
      :type: int

   .. py:attribute:: search_active_index
      :type: int

   .. py:attribute:: search_pending_scroll
      :type: bool

   .. py:attribute:: search_focus_requested
      :type: bool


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

      Title in the header; *medium_title* and *compact_title* are used when the window is narrow.

   .. py:attribute:: medium_title
      :type: str | None

   .. py:attribute:: compact_title
      :type: str | None

   .. py:attribute:: show_title_icon
      :type: bool

   .. py:attribute:: base_dir
      :type: str | None

   .. py:attribute:: external_pdf_path
      :type: str | None

   .. py:attribute:: enable_image_lightbox
      :type: bool

      True: clicking an image enlarges it.

   .. py:attribute:: show_image_captions
      :type: bool

      True: images show their *alt* text as a caption.

   .. py:attribute:: enable_table_tooltips
      :type: bool

   .. py:attribute:: max_toc_heading_level
      :type: int

      Deepest heading level listed in the sections pulldown.

   .. py:attribute:: toc_width
      :type: float

      Width of the sections pulldown.

   .. py:attribute:: parent_zoom
      :type: float

   .. py:attribute:: scale_row2_with_zoom
      :type: bool

   .. py:attribute:: show_header_row1
      :type: bool

   .. py:attribute:: show_title
      :type: bool

   .. py:attribute:: zoom_commit_delay_sec
      :type: float

   .. py:attribute:: show_header_row2
      :type: bool

   .. py:attribute:: show_scroll_reset_button
      :type: bool

   .. py:attribute:: show_search_button
      :type: bool

   .. py:attribute:: enable_search_shortcut
      :type: bool

      True: :kbd:`Ctrl+F` (:kbd:`Cmd+F`) opens the search bar while the viewer is focused. Off by default, so the key reaches X-Plane.

   .. py:attribute:: show_opacity_controls
      :type: bool

   .. py:attribute:: show_theme_picker
      :type: bool

   .. py:attribute:: show_footer
      :type: bool

   .. py:attribute:: show_footer_close_button
      :type: bool

   .. py:attribute:: footer_hint
      :type: str | None

   .. py:attribute:: show_fit_button
      :type: bool

   .. py:attribute:: show_cursor_toggle
      :type: bool

   .. py:attribute:: show_pop_out_button
      :type: bool

   .. py:attribute:: show_vr_button
      :type: bool

   .. py:attribute:: show_close_button
      :type: bool

   .. py:attribute:: show_reload_button
      :type: bool

   .. py:attribute:: is_popped_out
      :type: bool

   .. py:attribute:: is_in_vr
      :type: bool

   .. py:attribute:: on_zoom_changed
      :type: Callable[[float, float], None] | None

      Called with ``(old_zoom, new_zoom)``.

   .. py:attribute:: on_fit_requested
      :type: Callable[[float], None] | None

   .. py:attribute:: on_cursor_toggled
      :type: Callable[[bool], None] | None

   .. py:attribute:: on_pop_out_toggled
      :type: Callable[[bool], None] | None

   .. py:attribute:: on_vr_requested
      :type: Callable[[], None] | None

   .. py:attribute:: on_close_requested
      :type: Callable[[], None] | None

      Called (no arguments) when a close button is clicked.

   .. py:attribute:: on_reload_requested
      :type: Callable[[], None] | None

      Called when the reload button is clicked.

   .. py:attribute:: on_transparency_toggled
      :type: Callable[[bool], None] | None

   .. py:attribute:: on_opacity_changed
      :type: Callable[[float], None] | None

   .. py:attribute:: on_theme_changed
      :type: Callable[[int], None] | None

      Called with the new theme index.


.. py:class:: DocumentTocEntry()

   One heading of a document (:attr:`DocumentViewerState.toc`, :func:`parse_markdown_toc`).

   .. py:attribute:: level
      :type: int

   .. py:attribute:: title
      :type: str

   .. py:attribute:: display_label
      :type: str

   .. py:attribute:: slug
      :type: str

   .. py:attribute:: byte_offset
      :type: int

   .. py:attribute:: content_y
      :type: float


.. py:class:: DocumentViewerTheme_

   The document viewer's themes.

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

