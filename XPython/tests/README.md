# Tests of XPPython3's ImGui windows and imgee

They run without X-Plane, in the installed XPPython3's own Python, on what is installed in `~/xp12` (or `$XPLANE`):
XPPython3's `xp_imgui`, the `imgui_bundle` and `imgee` packages, and, for `test_gallery.py`, the sample plugin
`PI_ImgeeGallery.py` (in `PythonPlugins` or its `samples`).

    PY=~/xp12/Resources/plugins/XPPython3/mac_x64/python3.12/Resources/Python.app/Contents/MacOS/Python
    for t in test_*.py; do $PY $t; done

`test_gallery.py --missing` lists the imgee functions which no example of the gallery shows.
