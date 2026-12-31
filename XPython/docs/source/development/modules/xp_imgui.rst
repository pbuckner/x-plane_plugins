xp_imgui
========

.. module:: xp_imgui

Note this is not automatically included with the ``xp`` module, *and* since you'll
be making imgui calls, make sure you import that module as well. To use::

  from XPPython3 import xp_imgui
  from imgui_bundle import imgui

See :doc:`/development/imgui` more information on (third-party) Dear ImGui, and API reference.
It is a rich third-party widget library
which allows you to add a wide-range of user-interactions very simply. You can
use it as a replacement for Laminar Widget user interface.

This ``xp_imgui`` module provides a bridge between X-Plane and Imgui library by supporting
your creation of an ImGui window. Within the window, you can make any ImGui calls.
We handle the mapping between X-Plane (graphics, keyboard, mouse-clicks) and ImGui.

The ImGui bindings themselves, and the ImGee extension are third-party libraries which
are automatically installed with XPPython3.

.. rst-class:: compact

* `imgui-bundle <https://github.com/pthom/imgui_bundle>`_ package::

    from imgui_bundle import imgui

* `imgee <https://pypi.org/project/imgee/>`_ package, see also :mod:`imgee`::

    import imgee


Class
-----

.. py:class:: Window(...)

 Return instance of `xp_imgui.Window`. Parameters are similar to those used with
 Laminar's window creator :func:`xp.createWindowEx`, with the exception that *only*
 ``draw()`` and optional ``drawAfter()`` callbacks are available.

 :param int left: 100
 :param int top: 200
 :param int right: 200
 :param int bottom: 100
 :param int visible: 0
 :param Callable draw: None
 :param Any refCon: None
 :param int decoration: :data:`xp.WindowDecorationRoundRectangle`
 :param int layer: :data:`xp.WindowLayerFloatingWindows`
 :param int contentType: :data:`xp.WindowContentTypeOpenGL`

 Parameter values have the same meaning as the Laminar function. The result is a creation
 of a "modern" Laminar window, with drawing set for ImGui.

 and, specific to :class:`Window` are some additional parameters, not part of :func:`xp.createWindowEx`:

 :param Callable drawAfter: None. Callback where OpenGL or Panel Graphics drawing can be performed
 :param str | module binding: 'pyimgui', Indicates *which* version of imgui is to be used: 'pyimgui' or 'bundle'. See :doc:`/development/imgui`.
 :param str defaultFontPath: None. Use a different font as the default. For 'bundle' binding, use Roboto-Regular from ``imgee.FONT_DIR``. Otherwise, use imgui's built-in Latin font.
 :param float defaultFontSize: 16 (pixels).
 :param int | SharedTheme theme: None. ImGee theme for window. Either an index into ``imgee.themes.THEME_NAMES``, or ``imgee.themes.SharedTheme`` (supported only with ``binding="bundle"``)


 .. warning:: ``binding="pyimgui"`` is deprecated and will be removed in XPPython3 v5.0.
    You should be using ``binding="bundle"`` for new development

 .. note:: By default, you can use OpenGL or Panel Graphics (depending on *contentType*)
           in the ``draw()`` function in addition to ImGui, to draw shapes and textures. However,
           because the imgui.drawList is drawn last, anything you draw using OpenGL or Panel Graphics
           *within draw()* will be drawn behind ImGui.

           To see it there, make the ImGui window's background transparent with
           :meth:`Window.setBackgroundAlpha`. Widgets, popups and tooltips are then drawn on top of
           your drawing: use this for a gauge, map or image with ImGui controls over it.

           To draw *over* ImGui, draw it in the ``drawAfter()`` callback: same signature, it just draws
           OpenGL or Panel Graphics *after* the ImGui stuff. (See :func:`myDrawAfterCallback`)

           Set contentType to :data:`xp.WindowContentTypePanelGraphics` for greater performance
           and the ability to use :doc:`panelgraphics` instead of OpenGL.

 Additional instance members and methods are exposed.

 The key callback is for specifying and drawing the ImGui elements. Your callback function should provide:

 .. py:function:: myDrawCallback(windowID, refCon)

    ``windowID`` is the standard X-Plane windowID.

    ``refCon`` is the reference constant provided with window creation.

    We'll set the ImGui context so all your draw callback needs to do is make calls
    to imgui::

      >>> def myDrawCallback(windowID, refCon):
      ...    imgui.button("Click me")
      ...

 .. py:function:: myDrawAfterCallback(windowID, refCon)

    ``windowID`` is the standard X-Plane windowID.

    ``refCon`` is the reference constant provided with window creation.

    We'll set context for Panel Graphics or OpenGL drawing (dependent on setting of window's
    ``contentType``). Note that drawAfter callback uses X-Plane's global
    coordinates: Y up, in the range of :func:`xp.getWindowGeometry`, just like regular
    X-Plane Windows. To draw over an ImGui item, save its position in ``draw()`` using ``imgui.get_item_rect_min()``
    and convert it with :meth:`Window.translateImguiToBoxel`.

See :doc:`/development/imgui` for additional details.

Window Objects
--------------

The following attributes and methods describe :py:class:`Window`'s public interface.

  .. py:attribute:: Window.windowID
     :type: XPLMWindowID

     The windowID created for the X-Plane window (internally created using :func:`xp.createWindowEx`).
     This attribute allows you to call most standard XP SDK window functions using *this* value::

       >>> myWindow = xp_imgui.Window(...)
       >>> xp.setWindowTitle(myWindow.windowID, "New Window Title")
       >>>

  .. py:attribute:: Window.imgui_context
     :type: ImGuiContext instance

     The ImGui context created when the window is created, result of ``imgui.create_context()``

  .. py:attribute:: Window.io
     :type: ImGuiIO instance

     The ImGui io created when the window is created, result of ``imgui.get_io()``

  .. py:method:: Window.delete() -> None

     Cleans up context and ultimately calls :func:`xp.destroyWindow` with this window's windowID.
     Use this *instead of* calling ``xp.destroyWindow(myWindow.windowID)``.

Convenience methods. You can use these, or their equivalent X-Plane SDK alternative:

  .. py:method:: Window.setTitle(title: str) -> None

     Identical to ``xp.setWindowTitle(self.windowID, title)``

  .. py:method:: Window.hasInputFocus() -> bool

     Identical to ``xp.hasKeyboardFocus(self.windowID)``

  .. py:method:: Window.requestInputFocus(req: bool)

     Identical to ``xp.takeKeyboardFocus(self.windowID if req else None)``

  .. py:method:: Window.setTheme(theme: Optional[int | SharedTheme]) -> None
  .. py:method:: Window.getTheme() -> SharedTheme | None

     Sets theme of this window either ImGui default (None), the index of one of the
     imgee themes, or an instance of SharedTheme.

     Theme can also be changed by using::

       win.getTheme().set(i)

  .. py:method:: Window.setDrawAfter(fn: Optional[Callable]) -> None
  .. py:method:: Window.getDrawAfter() -> Optional[Callable]

     Set and retrieve ``drawAfter`` callback. None disables callback.

  .. py:method:: Window.setCursorHandling(enabled: bool) -> None
  .. py:method:: Window.getCursorHandling() -> bool

     Set and retrieve cursor handling for this window: by default cursor handling is enabled
     which causes ImGui to manage the cursor shape. When enabled, X-Plane's cursor is hidden
     over the ImGui window.

  .. py:method:: Window.setScrolling(allowed: bool) -> None
  .. py:method:: Window.getScrolling() -> bool

     Set and retrieve scrolling status. Allowed by default, this controls the scrolling
     of the window as a whole. If not allowed, content taller than the window size is clipped.

  .. py:method:: Window.setBackgroundAlpha(alpha: Optional[float]) -> None
  .. py:method:: Window.getBackgroundAlpha() -> Optional[float]

     Set and retrieve the opacity of the window's ImGui background, from 0.0 (not drawn) to
     1.0 (opaque). None, the default, uses the theme's own. Any other value raises ``ValueError``.

     With 0.0, OpenGL or Panel Graphics drawn in ``draw()`` is visible behind the widgets::

       win.setBackgroundAlpha(0.0)

       def draw(windowID, refCon):
           left, top, right, bottom = xp.getWindowGeometry(windowID)
           xp.polygon(xp.makeColor(0, 0, 0.3, 1),        # Panel Graphics, behind
                      [(left, bottom), (left, top), (right, top), (right, bottom)])
           imgui.button("Click me")                      # ImGui, on top

     Only the window's background changes: widgets, child windows, popups and the window's border
     keep their own colors. Your drawing uses X-Plane's coordinates, as in ``drawAfter()``.

  .. py:method:: Window.setVisible(visible: bool = True) -> None
  .. py:method:: Window.isVisible() -> bool

     Sets visibility of the window (:func:`xp.getWindowIsVisible` and :func:`xp.setWindowIsVisible`)

  .. py:method:: Window.setOnClose(fn: Optional[Callable[["Window"], None]]) -> None

     Function to call when the user closes the window. ``None`` disables callback.

     X-Plane has no close callback on windows. "Closed" windows are merely hidden. If you want to
     actually delete the window::

       imgWindow.setOnClose(lambda win: win.delete())

     Note that when you call ``imgWindow.setVisible(False)``, this ``setOnClose()`` is not called.


  .. py:method:: Window.translateImguiToBoxel(x: float, y: float) -> tuple[int, int]

     ImGui uses a different coordinate system than X-Plane windows, this converts from ImGui
     to X-Plane.



Internal methods. These provide the translation to/from X-Plane and ImGui. You should not need
to call these directly. However, if you see incorrect behavior, view the source and suggest
an update to me!

  .. py:method:: Window.imguiDrawWindow(windowID, inRefCon) -> None


See :doc:`/development/imgui` for examples and details.

AvionicsDevice
--------------

.. py:class:: AvionicsDevice(...)

 Return instance of `xp_imgui.AvionicsDevice`: ImGui drawn onto the screen of a
 cockpit device, rather than into a floating window. Parameters are similar to
 those used with :func:`xp.createAvionicsEx`.

 :param int screenWidth: 400
 :param int screenHeight: 300
 :param int bezelWidth: None
 :param int bezelHeight: None
 :param int screenOffsetX: None
 :param int screenOffsetY: None
 :param Callable screenDraw: None. (Named ``draw`` in XPPython3 v4.8.0; the old name still works, but is deprecated.)
 :param Any refCon: None
 :param Callable bezelDraw: None
 :param Callable brightness: None
 :param str deviceID: 'xppython3.imgui.device'
 :param str deviceName: 'imgui device'
 :param int contentType: :data:`xp.WindowContentTypePanelGraphics`

 The bezel defaults to the screen plus *bezelPad* on each side, with the screen
 centered in it; set *bezelWidth* / *bezelHeight* / *screenOffsetX* /
 *screenOffsetY* to place it yourself.

 .. note:: *contentType* must be :data:`xp.WindowContentTypePanelGraphics`, and any
           other value raises ``ValueError``. The OpenGL renderer requires a
           windowID and window geometry, which a device does not have.

           As with :class:`Window` above, you can draw using Panel Graphics in the ``drawAfter``
           callback.

 Additional parameters, not part of :func:`xp.createAvionicsEx`:

 :param int bezelPad: 20
 :param Callable drawAfter: None. Callback where Panel Graphics drawing can be performed (OpenGL not permitted)
 :param str | module binding: 'bundle', Indicates *which* version of imgui is to be used: 'pyimgui' or 'bundle'. See :doc:`/development/imgui`. Note this default value is different from :class:`Window`.
 :param str defaultFontPath: None. Use a different font as the default. For 'bundle' binding, use Roboto-Regular from ``imgee.FONT_DIR``. Otherwise, use imgui's built-in Latin font.
 :param float defaultFontSize: 16 (pixels).
 :param int | SharedTheme theme: None. ImGee theme for window. Either an index into ``imgee.themes.THEME_NAMES``, or ``imgee.themes.SharedTheme`` (supported only with ``binding="bundle"``)

 .. warning:: ``binding="pyimgui"`` is deprecated and will be removed in XPPython3 v5.0.
    You should be using ``binding="bundle"`` for new development (which is the default
    value for :class:`AvionicsDevice`.)

 Your ``screenDraw()`` callback provides the ImGui elements for the device **screen**:

 .. py:function:: myAvionicsDrawCallback(avionicsID, refCon)

    ``avionicsID`` is the standard X-Plane :class:`xp.XPLMAvionicsID`.

    ``refCon`` is the reference constant provided at device creation::

      >>> def drawScreen(avionicsID, refCon):
      ...    imgui.button("Click me")
      ...

 .. py:function:: myAvionicsDrawAfterCallback(avionicsID, refCon)

    ``avionicsID`` is the standard X-Plane :class:`xp.XPLMAvionicsID`.

    ``refCon`` is the reference constant provided at device creation::

      Drawing code must be Panel Graphics.


 The *bezel* is not ImGui. Your optional ``bezelDraw(r, g, b, refCon)`` callback
 draws it with plain :doc:`panelgraphics` calls, and is called only while the
 pop-up is visible; *r*, *g*, *b* are the ambient tint X-Plane wants it modulated
 by. The optional ``brightness(rheoValue, ambientBrightness, busVoltsRatio,
 refCon)`` callback returns the screen brightness, defaulting to full --- note a
 device bound to a 3-D object reports ``busVoltsRatio = -1``, as it is not on the
 aircraft bus.

 Recall that the screen is drawn *over* the bezel, so at a minimum you may want to
 draw a black background using something like::

   def myBezelDraw(*args):
       xp.polygon(xp.makeColor(0, 0, 0, 1), [(0, 0), (0, bezelHeight), (bezelWidth, bezelHeight), (bezelWidth, 0)])

 *bezelDraw* and *drawAfter* use X-Plane coordinates, not ImGui: Y up.
 The origin (0, 0) for bezelDraw is the lower left of the bezel (not the X-Plane screen).
 The origin (0, 0) for drawAfter is the lower left of the device screen, which is offset from
 bezel origin.

AvionicsDevice Objects
----------------------

The following attributes and methods describe :py:class:`AvionicsDevice`'s public
interface. ``imgui_context`` and ``io`` are as described for :py:class:`Window`.

  .. py:attribute:: AvionicsDevice.avionicsID
     :type: XPLMAvionicsID

     The device created for you (internally using :func:`xp.createAvionicsEx`). Use
     it with the standard SDK avionics functions::

       >>> device = xp_imgui.AvionicsDevice(...)
       >>> xp.setAvionicsPopupVisible(device.avionicsID)
       >>>

  .. py:method:: AvionicsDevice.delete() -> None

     Cleans up the ImGui context and renderer and ultimately calls
     :func:`xp.destroyAvionics`. Use this *instead of*
     ``xp.destroyAvionics(myDevice.avionicsID)``.

  .. py:method:: AvionicsDevice.popup(visible: bool = True) -> None

     Show or hide the 2-D pop-up window. Identical to
     ``xp.setAvionicsPopupVisible(self.avionicsID, 1 if visible else 0)``.

  .. py:method:: AvionicsDevice.isPopupVisible() -> bool

     Identical to ``xp.isAvionicsPopupVisible(self.avionicsID)``.

  .. py:method:: AvionicsDevice.hasInputFocus() -> bool

     Identical to ``xp.hasAvionicsKeyboardFocus(self.avionicsID)``.

  .. py:method:: AvionicsDevice.requestInputFocus(req: bool) -> None

     ``req=True`` calls :func:`xp.takeAvionicsKeyboardFocus`. Unlike the window
     case, ``req=False`` does nothing: the SDK has no avionics equivalent of
     ``takeKeyboardFocus(0)``, so X-Plane drops focus on its own. Focus applies
     only to the pop-up --- typing is not routed to a device drawn on a 3-D
     object or in the panel.

  .. py:method:: AvionicsDevice.setTheme(theme: Optional[int | SharedTheme]) -> None
  .. py:method:: AvionicsDevice.getTheme() -> SharedTheme | None

     Sets theme of this window either ImGui default (None), the index of one of the
     imgee themes, or an instance of SharedTheme.

     Theme can also be changed by using::

       device.getTheme().set(i)

  .. py:method:: AvionicsDevice.setDrawAfter(fn: Optional[Callable]) -> None
  .. py:method:: AvionicsDevice.getDrawAfter() -> Optional[Callable]

     Set and retrieve ``drawAfter`` callback. None disables callback.

  .. py:method:: AvionicsDevice.setScrolling(allowed: bool) -> None
  .. py:method:: AvionicsDevice.getScrolling() -> bool

     Set and retrieve scrolling status. Allowed by default, this controls the scrolling
     of the window as a whole. If not allowed, content taller than the window size is clipped.

  .. py:method:: AvionicsDevice.setBackgroundAlpha(alpha: Optional[float]) -> None
  .. py:method:: AvionicsDevice.getBackgroundAlpha() -> Optional[float]

     Set and retrieve the opacity of the screen's ImGui background, from 0.0 (not drawn) to
     1.0 (opaque). None, the default, uses the theme's own. With 0.0, Panel Graphics drawn in
     ``screenDraw()`` is visible behind the widgets. See :meth:`Window.setBackgroundAlpha`.

See :doc:`/development/imgui_avionics` for examples and details.

