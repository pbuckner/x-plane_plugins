ImGee Gallery
=============

.. py:currentmodule:: imgee

The sample plugin ``PI_ImgeeGallery.py`` shows most of ImGee as small, working examples: each one live, beside the
Python code which draws it.

* Choose an example on the left, or search for a word (``slider``) or a function (``reset_button``).
* :guilabel:`Open in Canvas` opens the code in the :doc:`ImGui Canvas </development/devel_canvas>`, where you can change
  it and see the result at once. The sketch you had there is kept: see :guilabel:`File` -> :guilabel:`Previous sketches`.
* :guilabel:`Copy` copies it. In your own window's class, ``enable()`` is what you do once, and ``draw()`` is the
  window's draw callback. The example *A plugin* shows a whole plugin.

To use it, copy the file from ``PythonPlugins/samples`` to ``PythonPlugins`` (see :doc:`/development/samples`), restart
X-Plane, and select :guilabel:`Plugins` -> :guilabel:`XPPython3: ImGee Gallery`. Or run it without X-Plane::

  $ Resources/plugins/XPPython3/tools/standalone.py PI_ImgeeGallery.py:Gallery
