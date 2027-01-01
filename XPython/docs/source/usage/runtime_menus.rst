XPPython3 Menus
===============

XPPython3 installs a single menu item, "XPPython3", on the plugin menu.

   .. image:: /images/xppython3menu.png

**About**
---------

**About** menu item further describes this plugin, including links to documentation
and current version number. It will indicate when a new version is available (we *never* automatically
update your version.)

   .. image:: /images/about.png
      :width: 600px

* **User Documentation** opens a browser to :doc:`/usage/installation_plugin`.

* **Plugin Development** also points here, but to the initial :doc:`/development/index` page.

* **Support** takes you to the main XPPython3 page on https://forums.x-plane.org, where you can ask for help.

* **Donate** allows you to gain karma points.

* **Changelog** points to the current :doc:`/changelog`.

* **Licenses** lists the software by others which XPPython3 includes or uses: :doc:`/THIRD-PARTY-LICENSES`.

.. Note:: If you're adventurous you can select "Include Betas" which will cause the plugin updater to look for
     the most recent beta software. Honestly, don't do this unless you're working directly with me, as
     god-only-knows what problems you may discover: *Beta* allows me to easily distribute a release to active
     developers around the world, but I don't always update for all platforms and versions.

     If you (or I) screw up and you download a non-working beta, you can always either uncheck "Include Betas"
     to download the latest stable version. Or, if we've really screwed up a beta, delete the XPPython folder and
     re-download the zip file, as if you were doing an initial installation.


**Preferences**
---------------

**Preferences** menu item pops up a dialog box which allows you to set XPPython3-specific preferences, including
version checking and usage data collection. This box is *also* automatically displayed the first time you run
XPPython3. See :doc:`preferences`.

   .. image:: /images/prefs.png
      :width: 640px

* **Documentation** opens a browser to :doc:`/usage/preferences`.

* **Save** records your changes to disk and closes the window:
  you will need to restart X-Plane to have them take effect.

* **Cancel** discards any changes and closes the window.

**Performance**
---------------

**Performance** menu item displays a list of all loaded XPPython3 plugins with some live performance statistics for each.

   .. image:: /images/perf.png
      :width: 500px
             
You can use this to see how a particular plugin is impacting your overall performance. For details, see :doc:`performance`.


**Version**
-----------

**Version** -- with an indication if you're using the most current version. If you're not,
selecting this item will attempt to update your XPPython3 version to the latest.
(It will not change Python versions, just XPPython3 plugin versions.) If successful, the new version
is downloaded, but you'll need to restart X-Plane to have the new plugin take effect.

Selecting this items will *always* attempt to update XPPython3, so even if the system thinks you have
the most current version, selecting this menu item will cause the Updater to download XPPython3 again.
This may be useful if you've messed up an installation: It *does not* change anything in your PythonPlugins
folder.

.. note:: If you have disabled version-checking under :doc:`preferences`, XPPython3 will be unable to determine
  which version is available, and will not attempt download a new version of XPPython3. You would need to
  (at least temporarily) enable version checking. Selecting the menu item will tell you so, with a button to open Preferences.
  
If all else fails, you can always re-download the zip file (mentioned in the :doc:`/usage/installation_plugin` page) and replace
your current XPPython3 folder with the contents of the zip file.

Once a new version is downloaded and verified, you'll need to *restart* X-Plane to load the new plugin.
  
**Download Samples**
--------------------

Refreshes python sample plugins by downloading the latest set from github and
putting them in the ``PythonPlugins/samples`` subdirectory. Moving a sample plugin from there up into
the ``PythonPlugins`` will enable it to be loaded by X-Plane. See :doc:`/development/samples`.

.. note:: Files of the same name in ``PythonPlugins/samples`` are replaced: if you've changed a sample, keep your
  copy somewhere else.
  
**Pip Package Installer**
-------------------------
*pip* is a python-based installer that is commonly used to install
python packages (i.e., modules or script libraries). While Python comes with lots of built-in libraries,
you may need to install some 3rd party libraries. Using this installer will make sure the
libraries are installed into the proper version of python on your computer. This is *not* to be used
to install X-Plane plugins. If your python plugin requires additional Python packages, your plugin should
tell you which packages you'll need to install.

With XPPython3, I've included all python standard libraries, and three commonly used non-standard libraries
with their dependencies, so you should not have to install them:

+ OpenGL
+ imgui
+ requests

With XPPython3 v4.4, I'll attempt to also install:

+ numpy
+ Pillow (PIL)
+ freetype
  
The same window lists the packages you have, and can upgrade or remove them. PIP is further described in :doc:`pip`.

**Reload Scripts**
------------------
Stop / Reload / Restart all python plugins.

All python plugins are:
    1) Disabled
    2) Stopped
    3) Reloaded
    4) Started
    5) Enabled

This allows plugins to clean up after themselves (via XPluginDisable / XPluginStop), and fully re-initialize (via
XPluginStart, XPluginEnable). We also attempt to unregister and delete resources no properly removed by the plugin
themselves.
  
When step #3 **Reloaded** occurs, we search for all possible plugins, so if you add or delete
a plugin, it will be updated. Also, existing python plugin code will be reloaded (aka ``importlib.reload()``)
which allows for XPPython3 to execute changed python code, very useful for debugging. Normal python3 reload
caveats apply (i.e., usually it works, but sometimes it doesn't.)
  
.. Caution:: While this works, note that some
  plugins do not clean up after themselves, so loading all python plugins may result in duplications. Note
  that "reloading" is really a developer tool and not particularly reliable, so use it if you can while
  you're developing new plugins, but otherwise restart X-Plane if you want to run a clean version. For example,
  it is a known problem that reloading XPPython3 after using the imgui module will crash the system.
