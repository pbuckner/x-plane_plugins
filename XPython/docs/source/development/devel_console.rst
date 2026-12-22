Console
=======

Console fully replaces previous "Mini Python" debugger, providing an interactive python shell with full
X-Plane SDK access. It is available from **XPPython3** -> **Devel** -> **Console** menu. It is included with XPPython3, no
installation is needed. It's features include:

* Code highlighting.

* Code completion using :kbd:`Tab`, with :kbd:`Ctrl+N` / :kbd:`Ctrl+P` or :kbd:`↑` :kbd:`↓` arrow keys to select from provided options (:kbd:`Ctrl+G` to hide list).

* Code hinting. If enabled, will automatically show python docstrings with function signature hints. The
  popup can be hidden using :kbd:`Ctrl+G`.

* Key shortcuts are documented using the :guilabel:`?` button: click the button to pin the information.

* Display options using :guilabel:`*` such as theme, font size (:kbd:`Ctrl+=`, :kbd:`Ctrl+-`, :kbd:`Ctrl+0`).

* Multi-line editor (:kbd:`Ctrl+M` or :guilabel:`Editor` button), making it easier to write functions.

* Search history (:kbd:`Ctrl+S`, SDK (:kbd:`/`), datarefs (:kbd:`?`), and commands (:kbd:`:`).

* Smart-copy. Normally, mouse-drag selection will precisely copy the selected characters. :kbd:`Option` -drag (:kbd:`Alt` -drag)
  causes a smart copy: Full lines are copied (even if only partially selected) and python prompts (`>>>`, `...`) are
  dropped.

As before, you can cut-and-paste examples from this documentation directly into Console to
have them execute in-sim.

.. note:: If you're using this on a Linux distro, you will need to install ``xclip`` (e.g., ``sudo apt install xclip``)
          to enable cut and paste.

.. image:: /images/devel_console.gif
           :width: 400px
           :align: center

Type a command or expression in the bottom field and press :kbd:`Return` or click the :guilabel:`Do` button and
your code will be executed, with the results being displayed in the scrolling window. Click on :guilabel:`?`
to access XPPython3 documentation in an external browser window.

We'll store your locals, so you can type::

  >>> a = 15
  >>> a + 6
  21

Plus, the ``xp`` module is already imported so it's immediately available::

  >>> xp.getSystemPath()
  '/Volumns/Disk1/X-Plane/'
  
A **History** of your input is maintained: Typing :kbd:`↑` or :kbd:`Ctrl+P` will display the previous command
you've typed, make repeated commands (or correcting typos) easy. You can also :kbd:`Ctrl+S` **Search** for
a phrase in history instead of traversing line-by-line. :kbd:`↓` or :kbd:`Ctrl+N` displays the next command
in your history.

Other editing keystrokes are available, and listed in a tooltip if you mouse-over :guilabel:`?`. Click on that
button and the key shortcuts window will be pinned visible.

The window can resized at any time and popped out. If you close the window, re-selecting the menu item
will cause it to be re-displayed.

While editing, the :kbd:`Tab` key will attempt to **auto-complete** the most recent command. If multiple completions
are possible, a list is displayed (with total count of items at the bottom). Use :kbd:`Ctrl+N` / :kbd:`Ctrl+P` to
scroll through the list, :kbd:`Enter` to select an item. Keep typing to refine the list, or :kbd:`Ctrl+G` to close it
without selecting.

.. image:: /images/console_complete.png
           :width: 300px
           :align: center

Code **signature hinting** is also available (if :guilabel:`Signature hints` checkbox is enabled). Automatically after entering a
left-parenthesis,
the function's code signature with type hinting is displayed. :kbd:`Ctrl+G` removes the hint temporarily, or you can un-check
:guilabel:`Signature hints` option.

.. image:: /images/console_hint.png
           :width: 600px
           :align: center

Where the hint isn't enough you can always use the standard python built-in ``help()`` function.

.. image:: /images/console_python_help.png
           :width: 600px
           :align: center
                   
We've added hundreds of directly executable examples in this XPPython3 documentation: You can
copy from your web browser and paste (paste using :kbd:`Ctrl+V`) into the console. Not sure what you're
looking for? You can also:

* **Search SDK**: Don't remember the exact function name? The window supports searching: Type
  a slash followed by a word and we'll search the ``xp`` module and return a list of matching
  functions and constants.

    >>> /font
    Font_Basic
    Font_Proportional
    Property_Font
    getFontDimensions
    >>> help(xp.getFontDimensions)
    Help on built-in function getFontDimensions in module XPLMGraphics:
    |
    getFontDimensions(fontID)
    |     Get information about font
    |
    |     Returns (width, height, digitsOnly). Proportional fonts
    |     return hopefully average width.
  
* **Search DataRefs**: Search through currently registered datarefs using a
  question mark. Your input will be interpreted as a case-insensitive regular
  expression.

    >>> ?G1000
    sim/cockpit/g1000/gcu478
    sim/graphics/misc/kill_g1000_ah
    sim/cockpit2/autopilot/vnav_armed
  
  Want to know more about the dataref, use :func:`xp.findDataRef` and :func:`xp.getDataRefInfo`.
   
* **Search Commands**: Search through currently registered commands using
  a colon. Your input will be interpreted as a case-insensitive regular
  expression.

    >>> :weather.*map
    [searching commands]
    sim/operation/toggle_weather_map   Toggle display of the weather map
    [completed]
    
  This *takes a few seconds* as we need to spawn a separate process to access the built-in webserver for details. 
  
Other common tasks:

* **Execute X-Plane Commands**:

    >>> pause_cmd = xp.findCommand('sim/operation/pause_toggle')
    >>> pause_cmd
    <capsule object "XPLMCommandRef" at 0x7566f330ad>
    >>> xp.commandOnce(pause_cmd)

* **Manipulate X-Plane DataRefs**:

    >>> time = xp.findDataRef('sim/time/zulu_time_sec')
    >>> time
    <capsule object "XPLMDataRef" at 0x7fc44329920>
    >>> xp.getDataf(time)
    44768.0
    >>> xp.getDataf(time)
    44771.2
    >>> xp.setDataf(time, 100)
    >>> xp.getDataf(time)
    102.1

    
* **Create Callback**: 

    >>> def myCallback(menuID, refCon):
    ...    xp.log("in callback")
    ...
    >>> xp.createMenu('New Menu', handler=myCallback)
    <capsule object "XPLMMenuIDRef" at 0x75334211d>

  Especially useful (but not required) for defining functions, use the Multi-line Editor (Press the :guilabel:`Editor` button or :kbd:`Ctrl+M`).
  You can type in multiple lines at a time and submit them all-at-once using the :guilabel:`Run` button. 

  For example, below, where I press :guilabel:`Run` and wonder why the window isn't visible. Then realize I forget
  to add ``visible = 1`` to the ``createWindowEx`` command. Make the edit and press :guilabel:`Run` again:

  .. image:: /images/console_multi.gif
             :width: 400px
             :align: center

  Make a mistake? Editor code is still in the multi-line buffer so you can edit and re-submit!

* **Debug your Plugin**: Note that you'll need access to *your* plugin from the interpreter.

  * ``xp.getPluginInstance(signature)`` returns the PythonInterface object for the plugin with
    the named *signature*.

  >>> instance = xp.getPluginInstance('test.myplugin')
  >>> instance
  <PythonPlugins.PI_MyPlugin.PythonInterface object at 0x7fd692ae73a0>

  From there, you'll be able to access your full plugin instance, updating instance attributes, calling
  instance methods.

  (Hint: ``self = xp.getPluginInstance('test.myplugin')`` makes working with *your* instance even easier
  because you can probably just cut & paste source code directly.)





