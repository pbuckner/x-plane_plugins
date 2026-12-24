Using ImGui
===========

XPPython3 supports **ImGui** ("Immediate Mode GUI"), the `Dear IMGUI <https://github.com/ocornut/imgui>`_ library.

For python, we must "wrap" the C/C++ library with bindings to make it available to python code. XPPython3
supports two different versions

* Old: the 'pyimgui' version is provided by a third party and accessible as::

    import imgui                         # the 'pyimgui' version

* New: the 'imgui-bundle' version, which XPPython3 installs for you (the ``imgui-bundle`` package), accessible as::

    from imgui_bundle import imgui       # the 'bundle' version

Yes, they're both named ``imgui``. You need to make sure you import the correct one. 

The two versions are superficially similar [#Example]_, but the older 'pyimgui' version has largely
stopped development with v1.82 ImGui source, and is not getting any improvements.
The 'bundle' version is actively maintained by the `imgui_bundle repository
<https://github.com/pthom/imgui_bundle>`_ and kept up-to-date with respect to the main source repository.
(As of 2026, imgui-bundle python module tracks ImGui C++ v1.93.)

  It is our intent to deprecate use of the 'pyimgui' module in favor of the actively updated 'bundle'
  version, likely when X-Plane moves past v12. For this reason, *all* code examples will
  use the new 'bundle' version.

XPPython3 installs ``imgui-bundle`` first time it runs, together with the ``imgee`` package
(``import imgee``), which adds ImGee's widgets: see :mod:`imgee`. Both are available for Windows x64, Linux x64,
and macOS 14 or later on Apple Silicon. The whole imgui-bundle is installed, so its other libraries (ImPlot ...)
can be used in your windows too.

If you're not familiar with **ImGui**, read about the C++ library, and discover the resource provided by:


.. rst-class:: compact

* `ImGui Playground <https://imgui-bundle.pages.dev/playground/>`_
* `ImGui Explorer <https://pthom.github.io/imgui_explorer/?lib=imgui&lang=python>`_ and interactive manual
* `ImGui Python API <https://imgui-bundle.pages.dev/doc/api/imgui/>`_  

.. note:: Earlier versions of XPPython3 provided a developer version of python imgui wrapper
          as part of standard XPPython3 installation in XPPython3/imgui folder. This is no longer
          supported. If your plugin had previously
          imported this library from XPPython3 packages, you need to change::

            from XPPython3 import imgui

          change to::

            from imgui_bundle import imgui


Test Plugin
-----------
We include a sample plugin which uses imgui: ``PI_imgui.py``, which can be found under ``PythonPlugins/samples/``. (:doc:`samples`) The sample is written to support either version of imgui: see comment at top of that file.

.. code-block:: none

  <X-Plane>/
  └─── Resources/
       └─── plugins/
            ├─── XPPython3/
            └─── PythonPlugins/
                 ├─── PI_imgui.py  ❮══════╗
                 └─── samples/            ║
                      └─── PI_imgui.py ❯══╝

Copy that file
into ``PythonPlugins/`` and restart X-Plane. You'll see a new menu item under Plugins, and each time you select it, we'll
display another copy of the popup window.

.. image:: /images/imgui.png

Next, :doc:`imgui_plugin`

|
|
|

ImGui related pages:

.. toctree::

   imgui_plugin
   imgui_avionics
   imgui_advanced
   

----

.. [#Example] For example, pyimgui has ``imgui.text_colored(text, r, g, b, a)``, |BR|
         imgui-bundle is written as ``imgui.text_colored(col, fmt)``.
