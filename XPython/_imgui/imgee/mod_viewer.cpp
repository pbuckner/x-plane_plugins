// _imgui.imgee.viewer: ImGee's turnkey DocumentViewer (extensions/DocViewer) and the two-layer
// zoomable viewport (extensions/Viewport), as Python objects that own their state.
#include "common.h"

// ---- ZoomableViewport ---------------------------------------------------------------------------------

struct ViewportObject {
    PyObject_HEAD
    ImGui::ZoomableViewportState s;
    bool open;                                          // between begin() and end()
};

static PyTypeObject ViewportType = {PyVarObject_HEAD_INIT(NULL, 0)};

static PyObject* vp_new(PyTypeObject* t, PyObject*, PyObject*) {
    ViewportObject* o = (ViewportObject*)t->tp_alloc(t, 0);
    if (o) { new (&o->s) ImGui::ZoomableViewportState(); o->open = false; }
    return (PyObject*)o;
}

static void vp_dealloc(ViewportObject* o) { o->s.~ZoomableViewportState(); Py_TYPE(o)->tp_free((PyObject*)o); }

static int vp_init(PyObject* self, PyObject* args, PyObject* kw) {
    if (PyTuple_GET_SIZE(args)) { PyErr_SetString(PyExc_TypeError, "ZoomableViewport() takes keyword arguments only"); return -1; }
    PyObject *k, *v;
    Py_ssize_t pos = 0;
    while (kw && PyDict_Next(kw, &pos, &k, &v))
        if (PyObject_SetAttr(self, k, v) < 0) return -1;
    return 0;
}

static PyObject* vp_begin(PyObject* self, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"str_id", "size", "flags", NULL};
    const char* id;
    PyObject* size = Py_None;
    int flags = ImGuiWindowFlags_HorizontalScrollbar;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|Oi", (char**)kwlist, &id, &size, &flags)) return NULL;
    ViewportObject* o = (ViewportObject*)self;
    PGEE_TRY
        pgee::enter();
        ImVec2 sz(0, 0);
        pgee::opt_vec2(size, &sz);
        bool r = ImGui::BeginZoomedViewport(id, o->s, sz, flags);
        o->open = true;                                 // end() is always required, as for BeginChild
        return PyBool_FromLong(r);
    PGEE_CATCH
}

static PyObject* vp_end(PyObject* self, PyObject*) {
    ViewportObject* o = (ViewportObject*)self;
    if (!o->open) { PyErr_SetString(PyExc_RuntimeError, "end() without begin()"); return NULL; }
    PGEE_TRY pgee::enter(); o->open = false; ImGui::EndZoomedViewport(o->s); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* vp_controls(PyObject* self, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"id_suffix", NULL};
    const char* suffix = "##imgee_zoom_ctrl";
    if (!PyArg_ParseTupleAndKeywords(args, kw, "|s", (char**)kwlist, &suffix)) return NULL;
    PGEE_TRY pgee::enter(); return PyBool_FromLong(ImGui::ZoomViewportControls(((ViewportObject*)self)->s, suffix)); PGEE_CATCH
}

static PyObject* vp_set_zoom(PyObject* self, PyObject* arg) {
    double z = PyFloat_AsDouble(arg);
    if (z == -1.0 && PyErr_Occurred()) return NULL;
    return PyBool_FromLong(((ViewportObject*)self)->s.SetZoom((float)z));
}
static PyObject* vp_step_zoom(PyObject* self, PyObject* arg) {
    double z = PyFloat_AsDouble(arg);
    if (z == -1.0 && PyErr_Occurred()) return NULL;
    return PyBool_FromLong(((ViewportObject*)self)->s.StepZoom((float)z));
}
static PyObject* vp_reset_zoom(PyObject* self, PyObject*) { return PyBool_FromLong(((ViewportObject*)self)->s.ResetZoom()); }
static PyObject* vp_toggle_reset_zoom(PyObject* self, PyObject*) { return PyBool_FromLong(((ViewportObject*)self)->s.ToggleResetZoom()); }
static PyObject* vp_percent(PyObject* self, void*) { return PyLong_FromLong(((ViewportObject*)self)->s.GetZoomPercent()); }

static PyObject* vp_get_zoom(PyObject* self, void*) { return PyFloat_FromDouble(((ViewportObject*)self)->s.zoom); }
static int vp_put_zoom(PyObject* self, PyObject* v, void*) {
    double z = v ? PyFloat_AsDouble(v) : -1.0;
    if (!v || (z == -1.0 && PyErr_Occurred())) { if (!v) PyErr_SetString(PyExc_TypeError, "cannot delete"); return -1; }
    ((ViewportObject*)self)->s.SetZoom((float)z);       // clamped to [min_zoom, max_zoom]
    return 0;
}

#define VP_M(f, T) {#f, T, (Py_ssize_t)(offsetof(ViewportObject, s) + offsetof(ImGui::ZoomableViewportState, f)), 0, NULL}
static PyMemberDef vp_members[] = {
    VP_M(default_zoom, T_FLOAT), VP_M(last_zoom, T_FLOAT), VP_M(min_zoom, T_FLOAT), VP_M(max_zoom, T_FLOAT),
    VP_M(wheel_step, T_FLOAT), VP_M(button_step, T_FLOAT), VP_M(enable_ctrl_wheel, T_BOOL), VP_M(border, T_BOOL),
    {NULL, 0, 0, 0, NULL}
};
static PyGetSetDef vp_getset[] = {
    {"zoom", vp_get_zoom, vp_put_zoom, "Content zoom (1.0 = 100%), clamped to [min_zoom, max_zoom].", NULL},
    {"zoom_percent", vp_percent, NULL, NULL, NULL},
    {NULL, NULL, NULL, NULL, NULL}
};
static PyMethodDef vp_methods[] = {
    {"begin", PGEE_KW vp_begin, METH_VARARGS | METH_KEYWORDS,
     "begin(str_id, size=None, flags=HorizontalScrollbar) -> bool: the zoomed content region. Always call end()."},
    {"end", vp_end, METH_NOARGS, NULL},
    {"controls", PGEE_KW vp_controls, METH_VARARGS | METH_KEYWORDS, "controls(id_suffix='##imgee_zoom_ctrl') -> changed: - / % / + / reset buttons."},
    {"set_zoom", vp_set_zoom, METH_O, NULL},
    {"step_zoom", vp_step_zoom, METH_O, NULL},
    {"reset_zoom", vp_reset_zoom, METH_NOARGS, NULL},
    {"toggle_reset_zoom", vp_toggle_reset_zoom, METH_NOARGS, "Reset to default_zoom, or back to the previous zoom (1-click A/B)."},
    {NULL, NULL, 0, NULL}
};

// ---- DocumentViewer -----------------------------------------------------------------------------------

struct ViewerObject {
    PyObject_HEAD
    ImGui::DocumentViewerState s;
    PyObject* opts;                                     // dict of DocumentViewerConfig options
    PyObject* on_close;                                 // callable or NULL
    PyObject* on_reload;
};

static PyTypeObject ViewerType = {PyVarObject_HEAD_INIT(NULL, 0)};

static const char* BOOL_OPTS[][2] = {
    {"show_title_icon", "showTitleIcon"}, {"enable_image_lightbox", "enableImageLightbox"},
    {"show_image_captions", "showImageCaptions"}, {"enable_table_tooltips", "enableTableTooltips"},
    {"scale_row2_with_zoom", "scaleRow2WithZoom"}, {"show_header_row1", "showHeaderRow1"},
    {"show_header_row2", "showHeaderRow2"}, {"show_scroll_reset_button", "showScrollResetButton"},
    {"show_search_button", "showSearchButton"}, {"enable_search_shortcut", "enableSearchShortcut"},
    {"show_opacity_controls", "showOpacityControls"}, {"show_theme_picker", "showThemePicker"},
    {"show_footer", "showFooter"}, {"show_footer_close_button", "showFooterCloseButton"},
    {"show_fit_button", "showFitButton"}, {"show_close_button", "showCloseButton"},
    {"show_reload_button", "showReloadButton"},
};
static const char* STR_OPTS[] = {"title", "medium_title", "compact_title", "base_dir", "footer_hint"};

static void viewer_fill(ViewerObject* o, ImGui::DocumentViewerConfig& c, std::vector<std::string>& keep) {
    keep.reserve(8);
    auto s = [&](const char* k) -> const char* {
        PyObject* v = PyDict_GetItemString(o->opts, k);
        if (!v || v == Py_None) return nullptr;
        keep.push_back(pgee::str(v));
        return keep.back().c_str();
    };
    auto b = [&](const char* k, bool& field) {
        PyObject* v = PyDict_GetItemString(o->opts, k);
        if (v) { int t = PyObject_IsTrue(v); if (t < 0) throw pgee::PyError(); field = t != 0; }
    };
    c.title = s("title"); c.medium_title = s("medium_title"); c.compact_title = s("compact_title");
    c.baseDir = s("base_dir"); c.footerHint = s("footer_hint");
    b("show_title_icon", c.showTitleIcon); b("enable_image_lightbox", c.enableImageLightbox);
    b("show_image_captions", c.showImageCaptions); b("enable_table_tooltips", c.enableTableTooltips);
    b("scale_row2_with_zoom", c.scaleRow2WithZoom); b("show_header_row1", c.showHeaderRow1);
    b("show_header_row2", c.showHeaderRow2); b("show_scroll_reset_button", c.showScrollResetButton);
    b("show_search_button", c.showSearchButton); b("enable_search_shortcut", c.enableSearchShortcut);
    b("show_opacity_controls", c.showOpacityControls); b("show_theme_picker", c.showThemePicker);
    b("show_footer", c.showFooter); b("show_footer_close_button", c.showFooterCloseButton);
    b("show_fit_button", c.showFitButton); b("show_close_button", c.showCloseButton);
    b("show_reload_button", c.showReloadButton);
    if (PyObject* v = PyDict_GetItemString(o->opts, "max_toc_heading_level")) {
        long x = PyLong_AsLong(v); if (x == -1 && PyErr_Occurred()) throw pgee::PyError(); c.maxTocHeadingLevel = (int)x;
    }
    if (PyObject* v = PyDict_GetItemString(o->opts, "toc_width")) {
        double x = PyFloat_AsDouble(v); if (x == -1.0 && PyErr_Occurred()) throw pgee::PyError(); c.tocWidth = (float)x;
    }
    c.userData = o;
    if (o->on_close) c.onCloseRequested = [](void* u) {
        PyObject* r = PyObject_CallNoArgs(((ViewerObject*)u)->on_close);
        if (r) Py_DECREF(r); else pgee::report_callback_error("DocumentViewer on_close");
    };
    if (o->on_reload) c.onReloadRequested = [](void* u) {
        PyObject* r = PyObject_CallNoArgs(((ViewerObject*)u)->on_reload);
        if (r) Py_DECREF(r); else pgee::report_callback_error("DocumentViewer on_reload");
    };
}

static PyObject* viewer_new(PyTypeObject* t, PyObject*, PyObject*) {
    ViewerObject* o = (ViewerObject*)t->tp_alloc(t, 0);
    if (!o) return NULL;
    new (&o->s) ImGui::DocumentViewerState();
    o->opts = PyDict_New();
    o->on_close = o->on_reload = nullptr;
    if (!o->opts) { Py_DECREF(o); return NULL; }
    return (PyObject*)o;
}

static int viewer_traverse(ViewerObject* o, visitproc visit, void* arg) {
    Py_VISIT(o->opts); Py_VISIT(o->on_close); Py_VISIT(o->on_reload);
    return 0;
}
static int viewer_clear(ViewerObject* o) { Py_CLEAR(o->opts); Py_CLEAR(o->on_close); Py_CLEAR(o->on_reload); return 0; }
static void viewer_dealloc(ViewerObject* o) {
    PyObject_GC_UnTrack(o);
    viewer_clear(o);
    o->s.~DocumentViewerState();
    Py_TYPE(o)->tp_free((PyObject*)o);
}

static bool known_opt(const char* k) {
    for (auto& b : BOOL_OPTS) if (!strcmp(k, b[0])) return true;
    for (auto s : STR_OPTS) if (!strcmp(k, s)) return true;
    return !strcmp(k, "max_toc_heading_level") || !strcmp(k, "toc_width");
}

static int viewer_init(PyObject* self, PyObject* args, PyObject* kw) {
    ViewerObject* o = (ViewerObject*)self;
    if (PyTuple_GET_SIZE(args)) { PyErr_SetString(PyExc_TypeError, "DocumentViewer() takes keyword arguments only"); return -1; }
    PyObject *k, *v;
    Py_ssize_t pos = 0;
    while (kw && PyDict_Next(kw, &pos, &k, &v)) {
        const char* key = PyUnicode_AsUTF8(k);
        if (!key) return -1;
        if (!strcmp(key, "on_close")) { Py_XSETREF(o->on_close, v == Py_None ? nullptr : Py_NewRef(v)); continue; }
        if (!strcmp(key, "on_reload")) { Py_XSETREF(o->on_reload, v == Py_None ? nullptr : Py_NewRef(v)); continue; }
        if (!known_opt(key)) { PyErr_Format(PyExc_TypeError, "DocumentViewer() got an unexpected option '%s'", key); return -1; }
        if (PyDict_SetItem(o->opts, k, v) < 0) return -1;
    }
    return 0;
}

static PyObject* viewer_draw(PyObject* self, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"str_id", "markdown", "size", NULL};
    const char* id;
    PyObject *md, *size = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sU|O", (char**)kwlist, &id, &md, &size)) return NULL;
    ViewerObject* o = (ViewerObject*)self;
    PGEE_TRY
        pgee::enter();
        ImVec2 sz(0, 0);
        pgee::opt_vec2(size, &sz);
        std::string text = pgee::str(md);
        ImGui::DocumentViewerConfig cfg;
        std::vector<std::string> keep;
        viewer_fill(o, cfg, keep);
        return PyBool_FromLong(ImGui::DocumentViewer(id, text, o->s, &cfg, sz));
    PGEE_CATCH
}

static PyObject* viewer_jump_to_heading(PyObject* self, PyObject* arg) {
    long i = PyLong_AsLong(arg);
    if (i == -1 && PyErr_Occurred()) return NULL;
    PGEE_TRY return PyBool_FromLong(ImGui::JumpToDocumentHeading(((ViewerObject*)self)->s, (int)i)); PGEE_CATCH
}

static PyObject* viewer_jump_to_anchor(PyObject* self, PyObject* arg) {
    PGEE_TRY return PyBool_FromLong(ImGui::JumpToDocumentAnchor(((ViewerObject*)self)->s, pgee::str(arg).c_str())); PGEE_CATCH
}

static PyObject* viewer_open_search(PyObject* self, PyObject*) {
    PGEE_TRY ImGui::OpenDocumentSearch(((ViewerObject*)self)->s); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* viewer_toc(PyObject* self, void*) {
    auto& toc = ((ViewerObject*)self)->s.toc;
    PyObject* out = PyList_New((Py_ssize_t)toc.size());
    for (size_t i = 0; out && i < toc.size(); i++)
        PyList_SET_ITEM(out, (Py_ssize_t)i, Py_BuildValue("(iss)", toc[i].level, toc[i].title.c_str(), toc[i].slug.c_str()));
    return out;
}

static PyObject* viewer_get_zoom(PyObject* self, void*) { return PyFloat_FromDouble(((ViewerObject*)self)->s.viewport.zoom); }
static int viewer_put_zoom(PyObject* self, PyObject* v, void*) {
    double z = v ? PyFloat_AsDouble(v) : -1.0;
    if (!v || (z == -1.0 && PyErr_Occurred())) { if (!v) PyErr_SetString(PyExc_TypeError, "cannot delete"); return -1; }
    ((ViewerObject*)self)->s.viewport.SetZoom((float)z);
    return 0;
}

static PyObject* viewer_getattro(PyObject* self, PyObject* name) {       // options read back as attributes
    PyObject* r = PyObject_GenericGetAttr(self, name);
    if (r || !PyErr_ExceptionMatches(PyExc_AttributeError)) return r;
    const char* k = PyUnicode_AsUTF8(name);
    if (k && known_opt(k)) {
        PyErr_Clear();
        PyObject* v = PyDict_GetItemString(((ViewerObject*)self)->opts, k);
        return Py_NewRef(v ? v : Py_None);
    }
    return NULL;
}

static int viewer_setattro(PyObject* self, PyObject* name, PyObject* v) {
    const char* k = PyUnicode_AsUTF8(name);
    if (k && known_opt(k)) {
        PyObject* opts = ((ViewerObject*)self)->opts;
        if (!v) return PyDict_DelItem(opts, name);
        return PyDict_SetItem(opts, name, v);
    }
    return PyObject_GenericSetAttr(self, name, v);
}

#define DV_M(f, T) {#f, T, (Py_ssize_t)(offsetof(ViewerObject, s) + offsetof(ImGui::DocumentViewerState, f)), 0, NULL}
static PyMemberDef viewer_members[] = {
    DV_M(theme_index, T_INT), DV_M(transparent_hud, T_BOOL), DV_M(window_opacity, T_FLOAT),
    DV_M(dynamic_cursors_enabled, T_BOOL), DV_M(is_open, T_BOOL), DV_M(active_toc_index, T_INT),
    {"on_close", T_OBJECT, offsetof(ViewerObject, on_close), 0, "Called when the viewer's close button is clicked."},
    {"on_reload", T_OBJECT, offsetof(ViewerObject, on_reload), 0, "Called when the reload button is clicked."},
    {NULL, 0, 0, 0, NULL}
};
static PyGetSetDef viewer_getset[] = {
    {"zoom", viewer_get_zoom, viewer_put_zoom, "Content zoom (1.0 = 100%).", NULL},
    {"toc", viewer_toc, NULL, "[(level, title, slug)] of the headings seen in the last draw.", NULL},
    {NULL, NULL, NULL, NULL, NULL}
};
static PyMethodDef viewer_methods[] = {
    {"draw", PGEE_KW viewer_draw, METH_VARARGS | METH_KEYWORDS,
     "draw(str_id, markdown, size=None) -> bool: the viewer (toolbar, TOC jump, find, zoom, themes) for this frame."},
    {"jump_to_heading", viewer_jump_to_heading, METH_O, "jump_to_heading(toc_index) -> bool"},
    {"jump_to_anchor", viewer_jump_to_anchor, METH_O, "jump_to_anchor(slug) -> bool, e.g. 'installation' or '#installation'"},
    {"open_search", viewer_open_search, METH_NOARGS, "Open the in-document Find bar."},
    {NULL, NULL, 0, NULL}
};

int pgee_init_viewer(PyObject* m) {
    ViewportType.tp_name = "XPPython3.xp_imgui.imgee.viewer.ZoomableViewport";
    ViewportType.tp_basicsize = sizeof(ViewportObject);
    ViewportType.tp_flags = Py_TPFLAGS_DEFAULT;
    ViewportType.tp_doc = "ZoomableViewport(**state): a region whose content zooms (50%..250%) while the window chrome stays 1.0x.";
    ViewportType.tp_new = vp_new;
    ViewportType.tp_init = vp_init;
    ViewportType.tp_dealloc = (destructor)vp_dealloc;
    ViewportType.tp_members = vp_members;
    ViewportType.tp_getset = vp_getset;
    ViewportType.tp_methods = vp_methods;

    ViewerType.tp_name = "XPPython3.xp_imgui.imgee.viewer.DocumentViewer";
    ViewerType.tp_basicsize = sizeof(ViewerObject);
    ViewerType.tp_flags = Py_TPFLAGS_DEFAULT | Py_TPFLAGS_HAVE_GC;
    ViewerType.tp_doc = "DocumentViewer(title=None, base_dir=None, show_*=..., on_close=None, ...): ImGee's turnkey\n"
                        "Markdown document viewer; keep one per document and call draw() every frame.";
    ViewerType.tp_new = viewer_new;
    ViewerType.tp_init = viewer_init;
    ViewerType.tp_dealloc = (destructor)viewer_dealloc;
    ViewerType.tp_traverse = (traverseproc)viewer_traverse;
    ViewerType.tp_clear = (inquiry)viewer_clear;
    ViewerType.tp_members = viewer_members;
    ViewerType.tp_getset = viewer_getset;
    ViewerType.tp_methods = viewer_methods;
    ViewerType.tp_getattro = viewer_getattro;
    ViewerType.tp_setattro = viewer_setattro;
    if (PyType_Ready(&ViewportType) < 0 || PyType_Ready(&ViewerType) < 0) return -1;
    Py_INCREF(&ViewportType);
    Py_INCREF(&ViewerType);
    if (PyModule_AddObject(m, "ZoomableViewport", (PyObject*)&ViewportType) < 0
        || PyModule_AddObject(m, "DocumentViewer", (PyObject*)&ViewerType) < 0)
        return -1;
    static const struct { const char* n; int v; } T[] = {
        {"THEME_CHARCOAL", ImGui::DocumentViewerTheme_Charcoal}, {"THEME_RUSTY", ImGui::DocumentViewerTheme_Rusty},
        {"THEME_DARK", ImGui::DocumentViewerTheme_Dark}, {"THEME_CLASSIC", ImGui::DocumentViewerTheme_Classic},
        {"THEME_LIGHT", ImGui::DocumentViewerTheme_Light},
    };
    for (auto& t : T)
        if (PyModule_AddIntConstant(m, t.n, t.v) < 0) return -1;
    return 0;
}
