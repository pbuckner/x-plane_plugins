ImGui Types
===========

.. module:: imgui_bundle.imgui

ImGui is not documented here, but we include some useful types for cross referencing.

Types
-----


Common ImGui types are included here

.. py:class:: MouseCursor_

   Mouse Cursor enumeration, see ``imgui.MouseCursor_.__members__``

   .. list-table::
      :header-rows: 1
      :widths: 25 75

      * - ``imgui.MouseCursor_``
        - cursor
      * - ``none`` (-1)
        - no cursor shown
      * - ``arrow`` (0)
        - the default arrow
      * - ``text_input``
        - text I-beam, as over ``imgui.input_text``
      * - ``resize_all``
        - four-way arrows (not used by Dear ImGui itself)
      * - ``resize_ns``
        - up/down arrows, as over a horizontal border; ImGee's mouse-wheel cursor
      * - ``resize_ew``
        - left/right arrows, as over a vertical border or a column
      * - ``resize_nesw``
        - diagonal arrows, as over a window's bottom-left corner
      * - ``resize_nwse``
        - diagonal arrows, as over a window's bottom-right corner
      * - ``hand``
        - pointing hand, for links (not used by Dear ImGui itself; ImGee's link widgets use it)
      * - ``wait``
        - busy: waiting for something to process or load
      * - ``progress``
        - busy, but the application is still interactive
      * - ``not_allowed``
        - a crossed circle: the interaction is not allowed

.. py:class:: SliderFlags_

   Slider and Drag widget enumeration, see ``imgui.SliderFlags_.__members__``

   .. list-table::
      :header-rows: 1
      :widths: 25 75

      * - ``imgui.SliderFlags_``
        - effect
      * - ``none`` (0)
        - default
      * - ``logarithmic``
        - a logarithmic scale (linear otherwise); consider ``no_round_to_format`` with it if the format shows few
          digits
      * - ``no_round_to_format``
        - the value is not rounded to the precision of the display format (e.g. ``%.3f``)
      * - ``no_input``
        - Ctrl+Click and Enter do not allow typing a value into the widget
      * - ``wrap_around``
        - going past one end wraps to the other (drags only)
      * - ``clamp_on_input``
        - a value typed with Ctrl+Click is clamped to the min/max (it may go out of bounds otherwise)
      * - ``clamp_zero_range``
        - clamp even when min == max == 0 (drags otherwise do not clamp then); use it when the limits change at
          run time
      * - ``always_clamp``
        - ``clamp_on_input | clamp_zero_range``
      * - ``no_speed_tweaks``
        - Shift and Ctrl do not change the drag speed
      * - ``color_markers``
        - multi-component sliders and drags (``slider_float3`` etc.) draw R/G/B/A markers on each component

.. py:class:: SelectableFlags_

   Selectable widget enumeration, see ``imgui.SelectableFlags_.__members__``

   .. list-table::
      :header-rows: 1
      :widths: 25 75

      * - ``imgui.SelectableFlags_``
        - effect
      * - ``none`` (0)
        - default
      * - ``no_auto_close_popups``
        - clicking it does not close the popup or menu it is in
      * - ``span_all_columns``
        - in a table, the highlight spans the whole row (the text stays in its column)
      * - ``allow_double_click``
        - double-clicks also count as presses; tell them apart with ``imgui.is_mouse_double_clicked(0)``
      * - ``disabled``
        - grayed out, and cannot be selected
      * - ``allow_overlap``
        - widgets drawn on top of it later (e.g. a button on the row) still get clicks
      * - ``highlight``
        - drawn as if hovered
      * - ``select_on_nav``
        - selected when keyboard or gamepad navigation moves onto it

   Combine flags with ``|``: ``imgui.SelectableFlags_.allow_double_click | imgui.SelectableFlags_.span_all_columns``.

.. py:class:: PopupFlags_

   Popup enumeration, see ``imgui.PopupFlags_.__members__``

   .. list-table::
      :header-rows: 1
      :widths: 30 70

      * - ``imgui.PopupFlags_``
        - effect
      * - ``none`` (0)
        - default
      * - ``no_reopen``
        - opening a popup which is already open does nothing (it is not moved, and its navigation is not reset)
      * - ``no_open_over_existing_popup``
        - do not open if another popup is already open at the same level
      * - ``mouse_button_left``
        - ``imgui.begin_popup_context_*()`` only: open on a left-button release (one button only)
      * - ``mouse_button_right``
        - ``imgui.begin_popup_context_*()`` only: open on a right-button release (one button only; the default)
      * - ``mouse_button_middle``
        - ``imgui.begin_popup_context_*()`` only: open on a middle-button release (one button only)
      * - ``no_open_over_items``
        - ``imgui.begin_popup_context_window()`` only: open only over empty space, not over items
      * - ``any_popup_id``
        - ``imgui.is_popup_open()`` only: ignore the id, and test for any popup
      * - ``any_popup_level``
        - ``imgui.is_popup_open()`` only: look at every level of the popup stack (default: the current level)
      * - ``any_popup``
        - ``any_popup_id | any_popup_level``

   For :func:`imgee.open_popup_at_item` and :func:`~imgee.open_popup_at_pos` (*popup_flags*),
   as for ``imgui.open_popup()``, the useful flags are ``no_reopen`` and ``no_open_over_existing_popup``.

.. py:class:: ComboFlags_

   Combo box enumeration, see ``imgui.ComboFlags_.__members__``

   .. list-table::
      :header-rows: 1
      :widths: 30 70

      * - ``imgui.ComboFlags_``
        - effect
      * - ``none`` (0)
        - default
      * - ``popup_align_left``
        - align the open list with the left edge of the box
      * - ``height_small``
        - list shows at most about 4 items
      * - ``height_regular``
        - list shows at most about 8 items (the default)
      * - ``height_large``
        - list shows at most about 20 items
      * - ``height_largest``
        - list shows as many items as fit
      * - ``no_arrow_button``
        - no square arrow button: only the box showing the choice
      * - ``no_preview``
        - only the square arrow button, no box showing the choice
      * - ``width_fit_preview``
        - the box is as wide as the current choice's text

   Use at most one of the ``height_*`` flags. Combine flags with ``|``:
   ``imgui.ComboFlags_.height_large | imgui.ComboFlags_.popup_align_left``.

   For :func:`imgee.file_picker_combo` (*flags*).
