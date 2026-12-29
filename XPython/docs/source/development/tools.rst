Tools
=====

More than just an API, XPPython3 includes tools to make it easier to write and debug X-Plane
plugins:

**Console**
-----------

See :doc:`devel_console`.

Built into XPPython3 (since v4.8.1) is a python shell running in a **Console** window.

.. image:: /images/devel_console.gif
  :width: 400px
  :align: center

Most of the XPPython3 API can be directly cut-and-pasted into the Console. For example,
:py:func:`xp.registerDrawCallback` documentation includes the following code::

  >>> def myDraw(phase, after, refCon):
  ...    xp.setGraphicsState(numberTexUnits=1)
  ...    xp.drawString([.9, 0, 0], 110, 175, "Hello there")
  ...
  >>> xp.registerDrawCallback(myDraw)
  1

Click on the ``>>>`` in the upper right corner of the code box to get remove the displayed
prompts::

  def myDraw(phase, after, refCon):
     xp.setGraphicsState(numberTexUnits=1)
     xp.drawString([.9, 0, 0], 110, 175, "Hello there")

  xp.registerDrawCallback(myDraw)

Copy the above code and then paste it directly at the prompt in the textbox, and you'll see the results!

**Canvas Editors**
------------------

See :doc:`devel_canvas`.

Added to XPPython3 (v4.8.1) is a set of **Canvas Editors** allowing
you to quickly test code OpenGL, PanelGraphics and ImGUI windows.

The **Canvas Editors** create *live* windows, whose draw() callbacks can be directly edited

.. image:: /images/devel_canvas.gif
  :width: 500px
  :align: center
          
Canvas Editors can also be run, for the most part, outside of X-Plane using the ``standalone.py`` tool, for example::

  $ Resources/plugins/XPPython3/tools/standalone.py imgui-canvas
  $ Resources/plugins/XPPython3/tools/standalone.py panel-canvas
  $ Resources/plugins/XPPython3/tools/standalone.py opengl-canvas

See :doc:`standalone`

**Plugin Performance**
----------------------

See :doc:`/usage/performance`.

XPPython3 monitors the performance of individual python plugins and displays this information
when you select the `XPPython3` -> `Performance` menu item.

**Debug Config Initialization**
-------------------------------

See :doc:`xppython3.ini`.

For debugging, we've added some run-time flags which can be configured and stored. These
increase the level of internal debugging output, and increase the frequency of buffer flushing.
Will slow down execution time a small bit, but may make your debugging easier.

**XPPythonGetDicts**
--------------------

See :doc:`xppythondicts`.

Internal XPPython3 datastructures are accessible to python plugins which may be helpful in your
debugging.

**Python Stubs**
----------------
 
See :doc:`stubs`.

Because the XPLM* modules are contained within a shared library, they are not useful for support tools such as
pylint. For this reason, we've included a set of ".pyi" stubs.
 
**Porting** from older plugin?
------------------------------

Note that XPPython3 is backward compatible to the API, but you will need
to make changes to support python3 vs. python2. That being said XPPython3 has a new simplified API which (though not
backward compatible) will make new code easier to write.

* :doc:`changesfromp2`
* :doc:`Porting from Python2 language <portingNotes>`

.. toctree::
   :hidden:

   devel_console
   devel_canvas
   standalone
   debugger
   /usage/performance
   xppython3.ini
   xppythondicts
   stubs
   changesfromp2
   portingNotes
