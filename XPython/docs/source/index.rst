XPPython3 Version 4
===================

   *XPPython3 is provided free without warranty with a permissive*
   `MIT license <https://github.com/pbuckner/x-plane_plugins/blob/master/LICENSE.txt>`_
   *subject to additional* :doc:`THIRD-PARTY-LICENSES`.

XPPython3 [#why]_ is a plugin for Laminar Research `X-Plane <https://www.x-plane.com>`_. It supports writing
of additional plugins using python3. This is a replacement for Sandy Barbour's excellent
`PythonInterface <http://www.xpluginsdk.org/python_interface.htm>`_ plugin, which supported only python2.

Curious? See `current usage graphs <https://maps.avnwx.com/x-plane/stats>`_. (This data
is optionally collected as described in :doc:`usage/preferences`.)

This is XPPython3 version 4 and includes both the X-Plane plugin as well as a private
version of Python3. Unlike previous versions of XPPython3, you no longer need to install
your own copy of Python.

* **X-Plane 12**

* **Python3** (included)
  
.. note::

   For **X-Plane 11** or other versions of python, you should use an earlier
   version of this plugin: `XPPython3 Version 3.1.5 <https://xppython3.rtfd.io/en/3.1.5/>`_,
   you *may* try using this **Version 4.x** with X-Plane 11: it appears to work with the older
   version of X-Plane, but this is not fully tested.

See :doc:`usage/installation_plugin` to install the plugin.

See :doc:`development/index` to write your own python plugins.

:doc:`changelog` lists current and previous versions.
  

|
|
|

Next: :doc:`usage/installation_plugin`

.. toctree::
   :hidden:
   :titlesonly:
      
   usage/installation_plugin
   usage/runtime_menus
   usage/pip
   usage/logfiles
   usage/add_plugin
   development/index
   Python SDK Modules <development/modules/index>
   development/samples
   development/udp/index
   changelog


----

.. [#why]             
    It's called XPPython3:

    1. "xpython" already exists (it's an all python version of python)

    2. "3" to emphasize it is python3, which is not fully backward compatible with python2.

