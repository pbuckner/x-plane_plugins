Standalone Graphics
===================

XPPython3 includes a tool which allows you to experiment with ImGui, OpenGL and PanelGraphics code
without needing to start up X-Plane. This is ``standalone.py``, found under ``XPPython3/tools``.
It should be invoked directly, with the appropriate canvas::

  $ Resources/plugins/XPPython3/tools/standalone.py imgui-canvas
  $ Resources/plugins/XPPython3/tools/standalone.py panel-canvas
  $ Resources/plugins/XPPython3/tools/standalone.py opengl-canvas

This opens the :doc:`Canvas Editor <devel_canvas>` without needing to start X-Plane.   

You can edit your ``draw()`` function within the Editor window and immediately see the results
in the popup window, independent from X-Plane.

Standalone uses the installed XPPython3 version of python and python modules.

Any data you need for your draw function you'll have to mock, perhaps by setting the global ``STATE``
data structure (as mentioned in :doc:`devel_canvas`.
You cannot call dataref routines from this stub. We have mocked some :py:mod:`xp`
functions, so you can use them::

  xp.getCycleNumber() -> int
  xp.getElapsedTime() -> float

  xp.generateTextureNumbers(count: int) -> List[int]
  xp.bindTexture2d(textureID: int, textureUnit: int) -> None
  xp.setGraphicsState(...) -> None

  xp.getWindowGeometry(XPLMWindowID) -> tuple[int, int, int, int]
  xp.setWindowGeometry(XPLMWindowID, left, top, right, bottom) -> None
  xp.getScreenSize() -> tuple[int, int]
  xp.log(str) -> None

(And a few others... see ``tools/_standalone/fake_xp.py`` if you're curious.)

We've also changed the working directory while in the script to match X-Plane root directory.
Therefore any calls you make to read files can use the same *relative* path as you'd use
in a real X-Plane installation.
