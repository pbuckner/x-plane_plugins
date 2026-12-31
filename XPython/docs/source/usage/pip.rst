Using PIP
=========

PIP is a Python Package Installer. Python, from python.org, includes a large number
of libraries to support most activities.

.. note:: If you're just trying to use this plugin don't worry about
          this feature: it is useful for developers looking to install non-standard
          libraries for more advanced functionality. You *may* be instructed
          to use **pip** once, if you install such an advanced plugin.

When you run third-party python plugins, those plugins may require libraries
not included with the base python installation. If that's the case, you
can install them using PIP. [#F1]_

To simplify matters within X-Plane, XPPython3 provides an interface to PIP.

.. _pip-package-installer:

Package Installation Example
----------------------------

pytz is a simple package, not initially included. It handles easily handles timezones in Python. This
makes it a great "first example".

1) XPPython3 Menu, select "Pip Package Installer"
2) Install package ``pytz``. Type in the package name and press Install. It will take a few seconds (depends on
   your Internet speed.) Though this package is not required by XPPython3, but it's a harmless example if you're
   looking to try something.

The **PIP Output** window shows what pip is doing, and finishes with either *Completed* or *Failed*. You can close it while pip is
still running: the output is also written to the :doc:`log file <logfiles>`.

If Pip fails because it cannot find an executable version of pip (most commonly on linux), send your log files to support
and we'll check it out.

.. image:: /images/pip_installer.png
   :width: 600px

Installing a package already installed is not a problem: it is upgraded, if there is a newer version. You can install multiple packages at the same time.


Managing Installed Packages
---------------------------

Open **Manage installed packages** in the same window to see what is installed.

.. image:: /images/pip_manage.png
   :width: 600px

* **Select a package's name** to see what it is for, when and how it was installed, and which plugins use it. (We look
  for ``import`` statements in your PythonPlugins folders and those of your aircraft, so a plugin which imports a package in some
  other way won't be listed.)

* **Check for updates** asks pypi.org for newer versions, and adds an **Upgrade** button to each package which has one. Packages
  installed from somewhere else, such as GitHub, are not offered an upgrade.

* **Remove** uninstalls a package, after asking you to confirm. If other plugins or packages use it, you'll be told which.

Packages used by XPPython3 are listed last. You shouldn't need to remove them but, for example to repair one, select its
name and then **Remove anyway...**. You'll be told if XPPython3 will install it again the next time X-Plane starts, or if you need
to do that yourself. A few cannot be removed, because the installer itself needs them.

After upgrading or removing a package, restart X-Plane: a plugin may already be using the previous version.

If you're looking to distribute your plugin which requires a non-standard python package, you should take a look
at automating installation using the XPPython3 :py:mod:`utils.xp_pip` module.

----

.. [#F1] You'll install python libraries using PIP: you do not install X-Plane plugins using PIP.
