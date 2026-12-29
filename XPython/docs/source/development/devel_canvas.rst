.. py:currentmodule:: xp          

Canvas
======

Canvas Editors allow you experiment with different drawing packages using live python.
They are available from **XPPython3** -> **Devel** -> **Canvas** menus, and are included with XPPython3.
Each type of drawing canvas has an Editor window containing python code to be executed and
a popup window showing the results of the Editor's ``draw()`` function.

.. image:: /images/devel_canvas.png
  :width: 600px
  :align: center

Changes made within the Editor window are immediately applied to the popup window. You have access
to the full X-Plane SDK, so you can use dataRefs, make SDK calls, etc.

Like the :doc:`devel_console`, code is highlighted; code completion and parameter hinting are available.

.. note:: Canvas Editors can also be run, for the most part, outside of X-Plane
          using the ``standalone.py`` tool, for example::

            $ Resources/plugins/XPPython3/tools/standalone.py imgui-canvas
            $ Resources/plugins/XPPython3/tools/standalone.py panel-canvas
            $ Resources/plugins/XPPython3/tools/standalone.py opengl-canvas

          See :doc:`standalone` for details.

As you type, updates are applied (unless you disable :guilabel:`Auto-apply`), partial code or syntax error will
properly display the error, allowing you to continue to update. Or press the :guilabel:`Revert` button to return
to the most recent running code. Manually press :guilabel:`Apply` and the popup window will come to the front (in case
you've lost it behind other windows!)

:guilabel:`Auto-apply` and :guilabel:`Reset state` are available by clicking the up arrow next to :guilabel:`Apply`. A green
arrow indicates Auto-apply is enabled, a white arrow indicates it is not enabled.

.. image:: /images/devel_canvas_apply.png
  :width: 200px
  :align: center
          
In the following example, we introduce an error by mis-typing ``imgui.same_line()``. Notice how the Editor indicates
there's an error and (for some errors) the exception is viewable in the popup window and the Output panel. We expose the
full traceback by toggling the Output panel.

.. image:: /images/canvas_revert.gif
           :align: center

If you're making larger changes to the code, you may want to snapshot it using the :guilabel:`File` button, which
allows you to save and load files into the editor. Normally, the snapshots are stored
under ``<X-Plane>/Output/preferences/XPPython3_Canvas/``.

.. image:: /images/canvas_file.png
           :align: center
           :width: 200px        

When you load an example or a file, the sketch it replaces is kept, if you had changed it. The last five are under
:guilabel:`File` -> :guilabel:`Previous sketches`.

As usual ``xp.log()`` sends output to the XPPython3Log.txt file, but ``print()`` and ``log()`` will send
output to the Canvas' Output panel, visible using the :guilabel:`Output` button

Canvas Editor Code
------------------

The purpose of the Canvas is to provide an environment which sets up window drawing. To that end, you
need to first determine *which type* of environment you want to use:

* **Panel Graphics**
  
  Mimics the ``draw()`` callback of :func:`createWindowEx` with :data:`WindowContentTypePanelGraphics`.
  As such, it takes two parameters, ``windowID``, and ``refCon``. A minimal content for the editor might be::

      def draw(windowID, refCon):
          xp.polygon(xp.makeColor(), [(0, 0), (50, 50), (100, 0)])

  With the result being a small white triangle loaded in the lower left of the window

  .. image:: /images/canvas_panel_basic.png
     :align: center
     :width: 450px
    
* **OpenGL Graphics**
  
  Mimics the ``draw()`` callback of :func:`createWindowEx` with :data:`WindowContentTypeOpenGL`.
  As such, it takes two parameters, ``windowID``, and ``refCon``. A minimal content for the editor might be::

      def draw(windowID, refCon):
          xpgl.drawTriangle(0, 0, 50, 50, 100, 0)

  With the result being a small white triangle loaded in the lower left of the window

  .. image:: /images/canvas_opengl_basic.png
     :align: center
     :width: 450px

* **ImGUI Graphics**

  Mimics the ``draw()`` callback of :class:`xp_imgui.Window`.
  As such, it takes two parameters, ``windowID``, and ``refCon``. A minimal content for the editor might be::

      def draw(windowID, refCon)"
          imgui.button("Click Me")

  With the result being a "Click Me" button in the upper left of the window.
  
  .. image:: /images/canvas_imgui_basic.png
     :align: center
     :width: 450px


Editor Configuration
--------------------
In addition to the required ``draw()`` function, there are some global / configuration parameters.

+--------------------------+----------------------------------------------------+
|Parameter and default     |Usage                                               |
+==========================+====================================================+
|``TITLE=f"{type} Canvas``"|Set the popup window to this string. This is        |
|                          |equivlent to :func:`xp.setWindowTitle`.             |
+--------------------------+----------------------------------------------------+
|``WIDTH = 480``           |Set *initial* width and/or height of window. Does   |
|                          |not update value if the window is resized. Clicking |
|``HEIGHT = 420``          |:guilabel:`Apply` will resize the window, if        |
|                          |applicable.  This is equivalent to the initial      |
|                          |parameters provided with window creation.           |
+--------------------------+----------------------------------------------------+
|``TRANSLATE = True``      |Translate (0,0) origin to lower left of the window  |
|                          |using ``xp.transformTranslate()``. We turn this on  |
|                          |by default for editing convenience. For regular     |
|                          |windows in X-Plane, you'll need to provide your own |
|                          |translation. Avionics windows automatically provide |
|                          |the translation. ImGui windows do not respond to    |
|                          |:func:`xp.transformTranslate`.                      |
+--------------------------+----------------------------------------------------+
|``SCALE = False``         |Scale the coordinate system using                   |
|                          |``xp.transformScale()``. We turn this off to match  |
|                          |regular window setup.                               |
|                          |                                                    |
|                          |We recommed you enable this to mimic Avionics Device|
|                          |windows which automatically scale and maintain      |
|                          |original aspect ratio in X-Plane.                   |
|                          |                                                    |
+--------------------------+----------------------------------------------------+
                                                                    
Editor Imports
--------------

You can import any python module as you normally would. We automatically import
these modules so you don't have to.

+-------------------------+---------------------------------------------------------------+
|Canvas Type              |Already imported modules                                       |
|                         |                                                               |
|                         |                                                               |
+=========================+===============================================================+
|                         |.. code::                                                      |
|Panel Graphics           |                                                               |
|                         |  from XPPython3. import xp                                    |
+-------------------------+---------------------------------------------------------------+
|                         |.. code::                                                      |
|ImGUI                    |                                                               |
|                         |  from XPPython3 import xp                                     |
|                         |  from imgui_bundle import imgui                               |
|                         |  import imgee                                                 |
|                         |  from imgee import markdown                                   |
|                         |  from imgee import timed_tooltip                              |
|                         |                                                               |
|                         |                                                               |
|                         |                                                               |
|                         |                                                               |
|                         |                                                               |
|                         |                                                               |
+-------------------------+---------------------------------------------------------------+
|                         |.. code::                                                      |
|OpenGL                   |                                                               |
|                         |  from XPPython3 import xp                                     |
|                         |  from XPPython3 import xpgl                                   |
|                         |  from XPPython3.xpgl.colors import Colors                     |
|                         |  from OpenGL import GL                                        |
|                         |                                                               |
|                         |                                                               |
|                         |                                                               |
+-------------------------+---------------------------------------------------------------+

Editor STATE
------------

A pre-defined object called ``STATE`` is defined within the Editor namespace. This
can be used to store values between calls to the ``draw()`` function. Attributes are
added automatically by simply setting them::

  STATE.foobar = 10

or setting their default value. Value gets set *only* if attribute is not already defined, or
when :guilabel:`Reset state` is clicked::

  STATE.default(foobar=[10, 'abc'])

For convenience, we pre-define some ``STATE`` attributes based on selected canvas type.
Recall that ``STATE.refCon``, if defined, will be passed for the callback parameter ``refCon``.

+--------------------+--------------------------------------------------------------------+
|Canvas Type         |Pre-defined STATE                                                   |
+====================+====================================================================+
|Panel Graphics      |.. code::                                                           |
|                    |                                                                    |
|                    |  BLACK = xp.makeColor(0, 0, 0, 1)                                  |
|                    |  WHITE = xp.makeColor(1, 1, 1, 1)                                  |
|                    |  font = XPLMFontHandle -> Roboto-Regular.ttf                       |
+--------------------+--------------------------------------------------------------------+
|ImGui               |.. code::                                                           |
|                    |                                                                    |
|                    |  BLACK = xp.makeColor(0, 0, 0, 1)                                  |
|                    |  WHITE = xp.makeColor(1, 1, 1, 1)                                  |
|                    |  font = XPLMFontHandle -> Roboto-Regular.ttf                       |
|                    |                                                                    |
|                    |Note these are the same as Panel Graphics, and are meaningful only  |
|                    |within the ``drawAfter()`` callback as it renders uses Panel        |
|                    |Graphics.                                                           |
+--------------------+--------------------------------------------------------------------+
|OpenGL              |.. code::                                                           |
|                    |                                                                    |
|                    |  BLACK = xpgl.colors.Color['black']                                |
|                    |  WHITE = xpgl.colors.Color['white']                                |
|                    |  font = xpgl.fonts.FontTrueType -> Roboto-Regular.ttf at 14px      |
|                    |                                                                    |
+--------------------+--------------------------------------------------------------------+

``STATE`` is a convenience object available only within the Canvas Editors: XPPython3 does
not provide ``STATE`` within a normally running plugin you create. That is, you'll have
create your own ``WHITE`` if you want to use it.

``STATE`` is often used in conjunction with ``enable()`` function (see next).

Editor Functions
----------------

The editor looks for particular functions to invoke:

``def draw(windowID: XPLMWindowID, refCon: Any):`` |BR|
``def draw(self, windowID: XPLMWindowID, refCon: Any):``

    This function is required and will be executed over-and-over with the results displayed in the
    popup window. Two parameters are required. ``windowID`` is the actual XPLMWindowID of the popup
    window. ``refCon`` will be set to the value of ``STATE.refCon``. This mimics your ability to pass
    information into a window ``draw()`` function via the reference constant.
       
    If three parameter are provided, the first parameter is assumed to be a class ``self``
    parameter, and will be set to the value of ``STATE``. This mimics your
    use of a ``draw()`` function which is a method of the ``PythonPlugin`` class.

    In your real code, you might pass some information into your ``draw()`` function
    per plugin through ``self``, but information per window through ``refCon``.

``def enable():`` |BR|
``def enable(self):``

    The ``enable()`` function is optional. It is called once, prior to calling ``draw()``.
    This is intended to be a proxy for ``XPluginInstance.XPluginEnable(self)``. This is where you
    might set the ``STATE`` object with things like::

      STATE.df = xp.findDataRef('sim/flightmodel/position/indicated_airspeed')
      STATE.flightLoop = xp.createFlightLoop(myFlightLoop)
      xp.scheduleFlightLoop(STATE.flightLoop, -1)

    -or, knowing the ``self`` is ``STATE``::

      self.df = xp.findDataRef('sim/flightmodel/position/indicated_airspeed')
      self.flightLoop = xp.createFlightLoop(myFlightLoop)
      xp.scheduleFlightLoop(self.flightLoop, -1)
      
``def disable():`` |BR|
``def disable(self):``

    The ``disable()`` function is optional. It is called once, immediately after :guilabel:`Apply`
    is pressed (or the auto-apply is triggered). This is intended to be a proxy for ``XPluginInstance.XPluginDisable(self)``.
    This is where you might report (e.g., ``log()``) the results of user interaction, or delete things
    which need to be cleaned up. Specifically, if you created a flight loop in ``enable()`` you'll need to
    delete it in ``disable()`` as otherwise, everything time the code is modified, ``enable()`` is called where it
    creates yet another flight loop.::
    
      def disable(self):
          log(f"Button clicked {self.num_clicks} times")
          if self.flightLoop:
              xp.deleteFlightLoop(myFlightLoop)
              self.flightLoop = None

    See the ``Flight loop`` canvas example which you can load clicking :guilabel:`File` -> :guilabel:`Examples` from
    any Canvas Editor (Note how each editor uses OpenGL, Panel Graphics or ImGUI to display the same thing).

``def drawAfter(windowID, refCon):``|BR|
``def drawAfter(self, windowID, refCon):``

    For the ImGUI canvas *only*, we provide the optional ``drawAfter()`` callback. This permits
    using Panel Graphics (e.g., not OpenGL) in the same window as ImGUI. Drawing with this function
    is subject to the same SCALE / TRANSLATE parameters as any Panel Canvas code.

    See the ``drawAfter overlay`` canvas example which you can load clicking :guilabel:`File` -> :guilabel:`Examples` while
    using the ImGui Canvas Editor..

.. 
    ----------------------------------------------
    Examples, and tie Help to something
    state, enable, draw, disable... 'after'? Try with panel graphics first

    state: {WHITE = xp.makeColor(1, 1, 1, 1),
            BLACK = xp.makeColor(1, 1, 1, 1),
            

    ----------------------------------------------
    
    
