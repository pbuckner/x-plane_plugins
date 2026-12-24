ImGee Themes
============

.. py:module:: imgee.themes

To use::

  import imgee
  from imgee import themes

ImGee includes color themes to augment with Dear ImGui's own themes.
A theme sets the colors (ImGui's *style*) of the current window when you apply it, so call these
from that window's draw callback.

Rather than applying a theme yourself, you will usually pass one to the window when you create it: see the *theme*
parameter of :class:`xp_imgui.Window` and :meth:`xp_imgui.Window.setTheme`. The window then applies it before its
background is drawn. Additionally, you can pass a :class:`SharedTheme` object, which allows you to coordinate
a group of windows to use the same theme.

Constants
---------

.. py:data:: THEME_NAMES
   :type: list[str]

   The themes, in index order::

     >>> themes.THEME_NAMES
     ['Charcoal (Default)', 'Rusty (Aviation)', 'ImGui Dark', 'ImGui Classic', 'ImGui Light', 'Paper Light']

   An index into this list, *not the string value*, is what :func:`apply_theme`, :class:`SharedTheme` and a window's *theme* parameter take.

.. py:data:: THEME_TIPS
   :type: list[str]

   A short Markdown description of each theme, in the same order as :data:`THEME_NAMES` -- convenient as the
   item tooltips of a theme picker, for example::

     changed, idx = imgee.select_pulldown_md("##theme", idx, themes.THEME_NAMES, themes.THEME_TIPS)
     
   .. image:: /images/imgee_themes.png
      :scale: 50%

Functions
---------

.. py:function:: apply_theme(idx) -> None

   :param int idx: Index into :data:`THEME_NAMES`

   Apply the theme to the current window.

SharedTheme
-----------

.. py:class:: SharedTheme(theme=0)

   :param int | Callable theme: Index into :data:`THEME_NAMES`, or a function which styles the current window

   A theme *choice* shared by a group of windows, typically all of one plugin's windows.
   Pass the same SharedTheme instance to each window (as its *theme*).
   Calling :meth:`set` from anywhere -- for example a theme picker in one of the
   windows -- changes them all, each on its next frame::

     self.theme = themes.SharedTheme()                               # owned by your plugin
     self.win1 = xp_imgui.Window(..., binding="bundle", theme=self.theme)
     self.win2 = xp_imgui.Window(..., binding="bundle", theme=self.theme)

     self.theme.set(1)                                               # both windows switch to Rusty

   Each window re-applies the theme only when it has changed. Calling :meth:`follow` costs
   nothing if the theme has not changed.
   "Shared" means shared by the windows you give the same object to (i.e., there is nothing global about it).
   Give each window its own SharedTheme instance (or simply an integer index) for independent themes.

   Instead of an index, *theme* can be a function which styles the current window, for your own colors::

     # 1. An existing styling function, passed as is:
     theme = themes.SharedTheme(imgee.style_colors_rusty)

     # 2. A theme with your own changes:
     def night():
         imgee.style_colors_charcoal()     # start from a theme...
         style = imgui.get_style()
         style.set_color_(imgui.Col_.text, imgui.ImVec4(1, .6, .2, 1))  # amber
         style.set_color_(imgui.Col_.window_bg, imgui.ImVec4(.05, .05, .05, 1))
         style.frame_rounding = 4.0

     theme.set(night)

     # 3. A lambda:
     theme.set(lambda: themes.apply_theme(5))

   Note that changing the *value* of a theme (e.g., ``night()`` above) will not cause a re-application of
   style with the new definition, as :meth:`follow` merely checks if the same function (or index) is being
   applied. Do :meth:`set(0)<SharedTheme.set>` then :meth:`set(night)<SharedTheme.set>` or pass a new function.


   .. py:property:: index
      :type: int

      The current theme as an index into :data:`THEME_NAMES`, or ``-1`` when it is a function.

   .. py:method:: set(theme) -> None

      :param int | Callable theme: The new theme

      Change the theme. Every window following this SharedTheme applies it before its next frame.
      Setting the theme it already has does nothing.

   .. py:method:: get() -> int | Callable

      :return: The current theme, as last set.

   .. py:method:: follow() -> None

      Apply the theme to the current window if it has changed since this window last applied it.

      A window created with this SharedTheme as its *theme* does this for you, before each frame. Call it yourself,
      at the start of your draw callback, only for a window created without one.

   .. py:method:: forget(ctx=None) -> None

      :param ctx: ImGui context to drop; None for the current one

      Drop a window from the SharedTheme's bookkeeping. Windows do this for you when they are deleted.



ImGee Theme Functions
---------------------

.. py:currentmodule:: imgee

These functions are part of the ``imgee`` module, *not* ``imgee.themes``. These can be use instead of :func:`imgee.themes.apply_theme`.
When used, they apply to the current window (when *dst* is None) or can be applied to a :class:`imgui.Style` object::

  rusty = imgui.Style()                    # a standalone style, not the window's
  imgee.style_colors_rusty(rusty)          # fill in Rusty's colors; the window is unchanged
  bg = rusty.color_(imgui.Col_.window_bg)  # ImVec4(0.18, 0.14, 0.12, 0.96)

.. py:function:: style_colors_charcoal(dst=None) -> None

   :param Style | None dst: Style to change (None: the current one)

   Apply ImGee's *Charcoal* theme: a modern slate / graphite flight-deck palette. It is ImGee's default.

   Alias:

   .. py:function:: apply_default_theme(...)

.. py:function:: style_colors_rusty(dst=None) -> None

   :param Style | None dst: Style to change (None: the current one)

   Apply ImGee's *Rusty* theme: warm aviation bronze and terracotta.

.. py:function:: style_colors_paper_light(dst=None) -> None

   :param Style | None dst: Style to change (None: the current one)

   Apply ImGee's *Paper Light* theme: a warm, low-glare light palette for daytime reading.


:func:`imgee.style_colors_charcoal` is the same as :func:`imgee.themes.apply_theme(0)<imgee.themes.apply_theme>`. Dear ImGui's own themes are
:func:`imgui.style_colors_dark`, :func:`imgui.style_colors_classic` and :func:`imgui.style_colors_light`.
      
