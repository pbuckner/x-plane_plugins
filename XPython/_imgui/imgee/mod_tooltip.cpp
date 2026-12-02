// _imgui.imgee.tooltip: ImGee's TimedTooltip (extensions/TimedTooltip/imgui_tooltip_ext.h) --
// stationary, dwell-timed tooltips with screen-edge clamping. Timing is in frames ("cycles").
// Text is always passed as data ("%s"), never as a printf format.
#include "common.h"

#include <map>
#include <utility>

namespace TT = ImGui::TimedTooltip;

// ---- Config: a TooltipConfig as a Python object ----------------------------------------------------

struct ConfigObject {
    PyObject_HEAD
    TT::TooltipConfig c;
};

static PyTypeObject ConfigType = {PyVarObject_HEAD_INIT(NULL, 0)};
static PyObject* g_default_config = nullptr;     // the Config ImGee points at (kept alive), or None

static PyObject* config_new(PyTypeObject* type, PyObject*, PyObject*) {
    ConfigObject* o = (ConfigObject*)type->tp_alloc(type, 0);
    if (o) new (&o->c) TT::TooltipConfig();
    return (PyObject*)o;
}

static void config_dealloc(ConfigObject* o) {
    o->c.~TooltipConfig();
    Py_TYPE(o)->tp_free((PyObject*)o);
}

#define F_INT(f)   {#f, [](PyObject* s, void*) -> PyObject* { return PyLong_FromLong(((ConfigObject*)s)->c.f); }, \
                    [](PyObject* s, PyObject* v, void*) -> int { long x = v ? PyLong_AsLong(v) : -1; \
                        if (!v || (x == -1 && PyErr_Occurred())) { if (!v) PyErr_SetString(PyExc_TypeError, "cannot delete"); return -1; } \
                        ((ConfigObject*)s)->c.f = (int)x; return 0; }, NULL, NULL}
#define F_FLOAT(f) {#f, [](PyObject* s, void*) -> PyObject* { return PyFloat_FromDouble(((ConfigObject*)s)->c.f); }, \
                    [](PyObject* s, PyObject* v, void*) -> int { double x = v ? PyFloat_AsDouble(v) : -1; \
                        if (!v || (x == -1.0 && PyErr_Occurred())) { if (!v) PyErr_SetString(PyExc_TypeError, "cannot delete"); return -1; } \
                        ((ConfigObject*)s)->c.f = (float)x; return 0; }, NULL, NULL}
#define F_BOOL(f)  {#f, [](PyObject* s, void*) -> PyObject* { return PyBool_FromLong(((ConfigObject*)s)->c.f); }, \
                    [](PyObject* s, PyObject* v, void*) -> int { int x = v ? PyObject_IsTrue(v) : -1; \
                        if (x < 0) { if (!v) PyErr_SetString(PyExc_TypeError, "cannot delete"); return -1; } \
                        ((ConfigObject*)s)->c.f = x != 0; return 0; }, NULL, NULL}
#define F_VEC2(f)  {#f, [](PyObject* s, void*) -> PyObject* { auto& v = ((ConfigObject*)s)->c.f; return Py_BuildValue("(dd)", (double)v.x, (double)v.y); }, \
                    [](PyObject* s, PyObject* v, void*) -> int { if (!v) { PyErr_SetString(PyExc_TypeError, "cannot delete"); return -1; } \
                        try { ((ConfigObject*)s)->c.f = pgee::vec2(v); return 0; } catch (...) { return -1; } }, NULL, NULL}
#define F_COL(f)   {#f, [](PyObject* s, void*) -> PyObject* { auto& v = ((ConfigObject*)s)->c.f; \
                        return Py_BuildValue("(dddd)", (double)v.x, (double)v.y, (double)v.z, (double)v.w); }, \
                    [](PyObject* s, PyObject* v, void*) -> int { if (!v) { PyErr_SetString(PyExc_TypeError, "cannot delete"); return -1; } \
                        try { ((ConfigObject*)s)->c.f = pgee::color(v); return 0; } catch (...) { return -1; } }, NULL, NULL}

static PyGetSetDef config_getset[] = {
    F_INT(hover_delay_cycles), F_INT(max_display_cycles), F_INT(grace_period_cycles),
    F_FLOAT(size_skew_multiplier), F_BOOL(enable_wiggle_latch),
    F_FLOAT(default_wrap_width), F_FLOAT(min_wrap_width), F_FLOAT(max_wrap_width),
    F_VEC2(padding), F_VEC2(item_spacing), F_VEC2(frame_padding), F_FLOAT(indent_spacing), F_FLOAT(bullet_spacing),
    {"font_scale_policy", [](PyObject* s, void*) -> PyObject* { return PyLong_FromLong((long)((ConfigObject*)s)->c.font_scale_policy); },
     [](PyObject* s, PyObject* v, void*) -> int { long x = v ? PyLong_AsLong(v) : -1;
         if (!v || (x == -1 && PyErr_Occurred())) { if (!v) PyErr_SetString(PyExc_TypeError, "cannot delete"); return -1; }
         ((ConfigObject*)s)->c.font_scale_policy = (TT::TooltipFontScalePolicy)x; return 0; }, NULL, NULL},
    F_FLOAT(font_scale_multiplier), F_FLOAT(font_scale),
    F_COL(bg_color), F_COL(border_color), F_COL(text_color),
    {NULL, NULL, NULL, NULL, NULL}
};

static const char* FIELD_NAMES[] = {"hover_delay_cycles", "max_display_cycles", "grace_period_cycles", "size_skew_multiplier",
    "enable_wiggle_latch", "default_wrap_width", "min_wrap_width", "max_wrap_width", "padding", "item_spacing", "frame_padding",
    "indent_spacing", "bullet_spacing", "font_scale_policy", "font_scale_multiplier", "font_scale", "bg_color", "border_color",
    "text_color", NULL};

static int config_init(PyObject* self, PyObject* args, PyObject* kw) {
    if (PyTuple_GET_SIZE(args) > 0) { PyErr_SetString(PyExc_TypeError, "Config() takes keyword arguments only"); return -1; }
    if (!kw) return 0;
    PyObject *k, *v;
    Py_ssize_t pos = 0;
    while (PyDict_Next(kw, &pos, &k, &v))
        if (PyObject_SetAttr(self, k, v) < 0) return -1;
    return 0;
}

static PyObject* config_copy(PyObject* self, PyObject*) {
    ConfigObject* o = (ConfigObject*)config_new(&ConfigType, nullptr, nullptr);
    if (o) o->c = ((ConfigObject*)self)->c;
    return (PyObject*)o;
}

static PyObject* config_replace(PyObject* self, PyObject* args, PyObject* kw) {      // copy.replace / dataclasses-like
    PyObject* o = config_copy(self, nullptr);
    if (o && config_init(o, args, kw) < 0) Py_CLEAR(o);
    return o;
}

static PyObject* config_repr(PyObject* self) {
    std::string out = "Config(";
    for (int i = 0; FIELD_NAMES[i]; i++) {
        PyObject* v = PyObject_GetAttrString(self, FIELD_NAMES[i]);
        PyObject* r = v ? PyObject_Repr(v) : nullptr;
        if (!r) { Py_XDECREF(v); return NULL; }
        out += std::string(i ? ", " : "") + FIELD_NAMES[i] + "=" + PyUnicode_AsUTF8(r);
        Py_DECREF(r); Py_DECREF(v);
    }
    return PyUnicode_FromString((out + ")").c_str());
}

static PyMethodDef config_methods[] = {
    {"copy", config_copy, METH_NOARGS, "An independent copy."},
    {"__copy__", config_copy, METH_NOARGS, NULL},
    {"__replace__", PGEE_KW config_replace, METH_VARARGS | METH_KEYWORDS, "A copy with some fields changed."},
    {NULL, NULL, 0, NULL}
};

// config argument: None -> ImGee's current default (nullptr)
static const TT::TooltipConfig* config_arg(PyObject* o) {
    if (!o || o == Py_None) return nullptr;
    if (!PyObject_TypeCheck(o, &ConfigType)) {
        PyErr_SetString(PyExc_TypeError, "config must be a tooltip.Config or None");
        throw pgee::PyError();
    }
    return &((ConfigObject*)o)->c;
}

// ---- functions --------------------------------------------------------------------------------------

static PyObject* get_config(PyObject*, PyObject*) {
    if (g_default_config && g_default_config != Py_None) return config_copy(g_default_config, nullptr);
    return config_new(&ConfigType, nullptr, nullptr);
}

static PyObject* get_default_config(PyObject*, PyObject*) {
    return Py_NewRef(g_default_config ? g_default_config : Py_None);
}

static PyObject* set_default_config(PyObject*, PyObject* cfg) {
    PGEE_TRY
        const TT::TooltipConfig* p = config_arg(cfg);
        PyObject* keep = (cfg == Py_None) ? Py_None : config_copy(cfg, nullptr);   // ImGee keeps the pointer
        if (!keep) return NULL;
        if (keep != Py_None) p = &((ConfigObject*)keep)->c; else Py_INCREF(Py_None);
        TT::SetDefaultTooltipConfig(p);
        Py_XSETREF(g_default_config, keep);
        Py_RETURN_NONE;
    PGEE_CATCH
}

static PyObject* text(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"text", "config", NULL};
    const char* s;
    PyObject* cfg = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|O", (char**)kwlist, &s, &cfg)) return NULL;
    PGEE_TRY pgee::enter(); return PyBool_FromLong(TT::Text(config_arg(cfg), "%s", s)); PGEE_CATCH
}

static PyObject* text_unformatted(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"text", "config", NULL};
    const char* s;
    PyObject* cfg = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|O", (char**)kwlist, &s, &cfg)) return NULL;
    PGEE_TRY pgee::enter(); return PyBool_FromLong(TT::TextUnformatted(s, config_arg(cfg))); PGEE_CATCH
}

static PyObject* text_md(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"markdown", "config", NULL};
    const char* s;
    PyObject* cfg = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|O", (char**)kwlist, &s, &cfg)) return NULL;
    PGEE_TRY pgee::enter(); return PyBool_FromLong(TT::TextMD(config_arg(cfg), "%s", s)); PGEE_CATCH
}

// A Markdown tooltip for the preceding item that also toggles on click (for links and info triggers).
static PyObject* text_md_link(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"markdown", "config", NULL};
    const char* s;
    PyObject* cfg = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|O", (char**)kwlist, &s, &cfg)) return NULL;
    PGEE_TRY pgee::enter(); return PyBool_FromLong(TT::TextMDLink(config_arg(cfg), "%s", s)); PGEE_CATCH
}

static PyObject* text_proxy(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"hash_id", "is_hovered", "text", "config", NULL};
    PyObject *id, *cfg = Py_None;
    int hovered;
    const char* s;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "Ops|O", (char**)kwlist, &id, &hovered, &s, &cfg)) return NULL;
    PGEE_TRY pgee::enter(); return PyBool_FromLong(TT::TextProxy(pgee::id(id), hovered != 0, config_arg(cfg), "%s", s)); PGEE_CATCH
}

static PyObject* text_md_proxy(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"hash_id", "is_hovered", "markdown", "config", NULL};
    PyObject *id, *cfg = Py_None;
    int hovered;
    const char* s;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "Ops|O", (char**)kwlist, &id, &hovered, &s, &cfg)) return NULL;
    PGEE_TRY pgee::enter(); return PyBool_FromLong(TT::TextMDProxy(pgee::id(id), hovered != 0, config_arg(cfg), "%s", s)); PGEE_CATCH
}

// A string id must hash to the same ImGuiID at begin and at end. ImGee's own str overloads call
// GetID() in both, but begin switches to the tooltip's window, so end hashed a different id, found
// no state, skipped its PopFont() and ImGui asserted ("Missing PopFont()"). Here the id resolved at
// begin (in the item's window) is remembered for the matching end.
static std::map<std::pair<ImGuiContext*, std::string>, ImGuiID> g_open_str_ids;

void pgee::forget_context_tooltips(ImGuiContext* ctx) {
    for (auto it = g_open_str_ids.begin(); it != g_open_str_ids.end();)
        it = (it->first.first == ctx) ? g_open_str_ids.erase(it) : std::next(it);
}

static PyObject* begin_stationary_tooltip(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"hash_id", "config", NULL};
    PyObject *id, *cfg = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "O|O", (char**)kwlist, &id, &cfg)) return NULL;
    PGEE_TRY
        pgee::enter();
        ImGuiID hid = pgee::id(id);
        bool open = TT::BeginStationaryTooltip(hid, config_arg(cfg));
        if (open && PyUnicode_Check(id))
            g_open_str_ids[{ImGui::GetCurrentContext(), pgee::str(id)}] = hid;
        return PyBool_FromLong(open);
    PGEE_CATCH
}

static PyObject* end_stationary_tooltip(PyObject*, PyObject* id) {
    PGEE_TRY
        pgee::enter();
        ImGuiID hid;
        if (PyUnicode_Check(id)) {
            auto it = g_open_str_ids.find({ImGui::GetCurrentContext(), pgee::str(id)});
            if (it == g_open_str_ids.end()) {
                PyErr_Format(PyExc_RuntimeError, "end_stationary_tooltip(%R) without a matching begin that returned True", id);
                return NULL;
            }
            hid = it->second;
            g_open_str_ids.erase(it);
        } else {
            hid = pgee::id(id);
        }
        TT::EndStationaryTooltip(hid);
        Py_RETURN_NONE;
    PGEE_CATCH
}

static PyObject* clear_active_tooltip(PyObject*, PyObject*) {
    PGEE_TRY pgee::enter(); TT::ClearActiveTooltip(); Py_RETURN_NONE; PGEE_CATCH
}

static PyMethodDef methods[] = {
    {"get_config", get_config, METH_NOARGS, "An editable COPY of the active configuration."},
    {"get_default_config", get_default_config, METH_NOARGS, "The Config set with set_default_config(), or None."},
    {"set_default_config", set_default_config, METH_O, "set_default_config(config): used by every call without its own (None: built-in). A copy is kept."},
    {"text", PGEE_KW text, METH_VARARGS | METH_KEYWORDS, "text(text, config=None) -> shown: a plain-text tooltip for the PRECEDING item"},
    {"text_unformatted", PGEE_KW text_unformatted, METH_VARARGS | METH_KEYWORDS, "text_unformatted(text, config=None) -> shown: like text(), never wrapped"},
    {"text_md_link", PGEE_KW text_md_link, METH_VARARGS | METH_KEYWORDS, "text_md_link(markdown, config=None) -> shown: as text_md, and clicking the item toggles it"},
    {"text_md", PGEE_KW text_md, METH_VARARGS | METH_KEYWORDS, "text_md(markdown, config=None) -> shown: a Markdown tooltip for the PRECEDING item"},
    {"text_proxy", PGEE_KW text_proxy, METH_VARARGS | METH_KEYWORDS, "text_proxy(hash_id, is_hovered, text, config=None) -> shown: explicit id and hover state"},
    {"text_md_proxy", PGEE_KW text_md_proxy, METH_VARARGS | METH_KEYWORDS, "text_md_proxy(hash_id, is_hovered, markdown, config=None) -> shown"},
    {"begin_stationary_tooltip", PGEE_KW begin_stationary_tooltip, METH_VARARGS | METH_KEYWORDS,
     "begin_stationary_tooltip(hash_id, config=None) -> bool: custom content for the preceding item;\n"
     "when True, draw and then call end_stationary_tooltip(hash_id)."},
    {"end_stationary_tooltip", end_stationary_tooltip, METH_O, NULL},
    {"clear_active_tooltip", clear_active_tooltip, METH_NOARGS, "Dismiss any tooltip in the current context."},
    {NULL, NULL, 0, NULL}
};

int pgee_init_tooltip(PyObject* m) {
    ConfigType.tp_name = "XPPython3.xp_imgui.imgee.tooltip.Config";
    ConfigType.tp_basicsize = sizeof(ConfigObject);
    ConfigType.tp_flags = Py_TPFLAGS_DEFAULT;
    ConfigType.tp_doc = "Tooltip configuration (ImGee's TooltipConfig). Config(**fields); copy(); sizes scale with the font.";
    ConfigType.tp_new = config_new;
    ConfigType.tp_init = config_init;
    ConfigType.tp_dealloc = (destructor)config_dealloc;
    ConfigType.tp_getset = config_getset;
    ConfigType.tp_methods = config_methods;
    ConfigType.tp_repr = config_repr;
    if (PyType_Ready(&ConfigType) < 0) return -1;
    g_default_config = Py_NewRef(Py_None);
    PyObject* enum_mod = PyImport_ImportModule("enum");
    PyObject* policy = enum_mod ? PyObject_CallMethod(enum_mod, "IntEnum", "s[(si)(si)(si)]", "FontScalePolicy",
                                                      "damped", 0, "fixed_chrome", 1, "linear_inherit", 2) : nullptr;
    Py_XDECREF(enum_mod);
    if (!policy) return -1;
    Py_INCREF(&ConfigType);
    if (PyModule_AddFunctions(m, methods) < 0 || PyModule_AddObject(m, "Config", (PyObject*)&ConfigType) < 0
        || PyModule_AddObject(m, "FontScalePolicy", policy) < 0)
        return -1;
    return 0;
}
