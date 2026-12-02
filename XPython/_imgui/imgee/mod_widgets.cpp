// _imgui.imgee.widgets: ImGee's immediate-mode controls. Value widgets return (changed, value), as
// imgee/pygee do; argument orders follow pygee where the widget exists there.
#include "common.h"

#define KW(name) PGEE_KW name, METH_VARARGS | METH_KEYWORDS

// item tooltips: a sequence of str (kept alive for the call)
struct CStrings {
    std::vector<std::string> s;
    std::vector<const char*> p;
    explicit CStrings(PyObject* seq) {
        if (seq && seq != Py_None) {
            s = pgee::strings(seq);
            for (auto& x : s) p.push_back(x.c_str());
        }
    }
    const char* const* ptr() const { return p.empty() ? nullptr : p.data(); }
};

// ---- toggles -----------------------------------------------------------------------------------

static PyObject* toggle_button(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "state", "size", "tooltips", "allow_mouse_wheel", NULL};
    const char* label;
    int state, wheel = 1;
    PyObject *size = Py_None, *tips = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sp|OOp", (char**)kwlist, &label, &state, &size, &tips, &wheel)) return NULL;
    PGEE_TRY
        pgee::enter();
        ImVec2 sz(0, 0);
        pgee::opt_vec2(size, &sz);
        CStrings t(tips);                                  // (off, on) markdown tooltips
        bool v = state != 0;
        bool changed = ImGui::ToggleButton(label, &v, sz, t.ptr(), wheel != 0);
        return pgee::changed_bool(changed, v);
    PGEE_CATCH
}

static PyObject* toggle_buttons(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "value", "label_off", "label_on", "size", "tooltips", "allow_mouse_wheel", NULL};
    const char *label, *off, *on;
    int value, wheel = 1;
    PyObject *size = Py_None, *tips = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "siss|OOp", (char**)kwlist, &label, &value, &off, &on, &size, &tips, &wheel))
        return NULL;
    PGEE_TRY
        pgee::enter();
        ImVec2 sz(0, 0);
        pgee::opt_vec2(size, &sz);
        CStrings t(tips);
        int v = value;
        bool changed = ImGui::ToggleButtons(label, &v, off, on, sz, t.ptr(), nullptr, wheel != 0);
        return pgee::changed_int(changed, v);
    PGEE_CATCH
}

// ---- sliders, drags and combos with reset ---------------------------------------------------------

static PyObject* slider_with_reset(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "v", "lo", "hi", "default", "wheel_step", "fmt", "reset_tooltip", "flags", NULL};
    const char *label, *fmt = "%.3f", *tip = nullptr;
    float v, lo, hi, dflt, step = 0.01f;
    int flags = 0;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sffff|fszi", (char**)kwlist, &label, &v, &lo, &hi, &dflt, &step, &fmt, &tip, &flags))
        return NULL;
    PGEE_TRY
        pgee::enter();
        bool c = ImGui::SliderWithReset(label, &v, dflt, lo, hi, fmt, flags, step, tip);
        return pgee::changed_float(c, v);
    PGEE_CATCH
}

static PyObject* slider_int_with_reset(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "v", "lo", "hi", "default", "wheel_step", "fmt", "reset_tooltip", "flags", NULL};
    const char *label, *fmt = "%d", *tip = nullptr;
    int v, lo, hi, dflt, flags = 0;
    float step = 1.0f;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "siiii|fszi", (char**)kwlist, &label, &v, &lo, &hi, &dflt, &step, &fmt, &tip, &flags))
        return NULL;
    PGEE_TRY
        pgee::enter();
        bool c = ImGui::SliderWithReset(label, &v, dflt, lo, hi, fmt, flags, step, tip);
        return pgee::changed_int(c, v);
    PGEE_CATCH
}

static PyObject* percent_slider(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "v", "default", "wheel_step", "fmt", "reset_tooltip", "lo", "hi", NULL};
    const char *label, *fmt = "%.0f%%", *tip = nullptr;
    float v, step = 0.01f, lo = 0.0f, hi = 1.0f;
    PyObject* dflt = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sf|Ofszff", (char**)kwlist, &label, &v, &dflt, &step, &fmt, &tip, &lo, &hi))
        return NULL;
    PGEE_TRY
        pgee::enter();
        bool c;
        if (dflt == Py_None) {
            c = ImGui::PercentSlider(label, &v, lo, hi, fmt, 0, step);
        } else {
            double d = PyFloat_AsDouble(dflt);
            if (d == -1.0 && PyErr_Occurred()) throw pgee::PyError();
            c = ImGui::PercentSliderWithReset(label, &v, (float)d, lo, hi, fmt, 0, step, tip);
        }
        return pgee::changed_float(c, v);
    PGEE_CATCH
}

static PyObject* drag_with_reset(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "v", "default", "speed", "lo", "hi", "fmt", "wheel_step", "reset_tooltip", "flags", NULL};
    const char *label, *fmt = "%.3f", *tip = nullptr;
    float v, dflt, speed = 1.0f, lo = 0.0f, hi = 0.0f, step = 0.0f;
    int flags = 0;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sff|fffsfzi", (char**)kwlist, &label, &v, &dflt, &speed, &lo, &hi, &fmt, &step, &tip, &flags))
        return NULL;
    PGEE_TRY
        pgee::enter();
        bool c = ImGui::DragWithReset(label, &v, dflt, speed, lo, hi, fmt, flags, step, tip);
        return pgee::changed_float(c, v);
    PGEE_CATCH
}

static PyObject* drag_int_with_reset(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "v", "default", "speed", "lo", "hi", "fmt", "wheel_step", "reset_tooltip", "flags", NULL};
    const char *label, *fmt = "%d", *tip = nullptr;
    int v, dflt, lo = 0, hi = 0, flags = 0;
    float speed = 1.0f, step = 0.0f;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sii|fiisfzi", (char**)kwlist, &label, &v, &dflt, &speed, &lo, &hi, &fmt, &step, &tip, &flags))
        return NULL;
    PGEE_TRY
        pgee::enter();
        bool c = ImGui::DragWithReset(label, &v, dflt, speed, lo, hi, fmt, flags, step, tip);
        return pgee::changed_int(c, v);
    PGEE_CATCH
}

static PyObject* combo_with_reset(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "current", "default", "items", "tooltips", "wrap", "reset_tooltip", "max_height_in_items", NULL};
    const char *label, *tip = nullptr;
    int cur, dflt, wrap = 0, max_h = -1;
    PyObject *items, *tips = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "siiO|Opzi", (char**)kwlist, &label, &cur, &dflt, &items, &tips, &wrap, &tip, &max_h))
        return NULL;
    PGEE_TRY
        pgee::enter();
        CStrings it(items), t(tips);
        bool c = ImGui::ComboWithReset(label, &cur, dflt, it.ptr(), (int)it.p.size(), max_h, wrap != 0, tip, t.ptr());
        return pgee::changed_int(c, cur);
    PGEE_CATCH
}

static PyObject* reset_button(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"btn_id", "modified", "width", "abutting", "restore", NULL};
    const char* id;
    int modified = 1, abutting = 0, restore = 0;
    float width = 0.0f;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|pfpp", (char**)kwlist, &id, &modified, &width, &abutting, &restore)) return NULL;
    PGEE_TRY
        pgee::enter();
        return PyBool_FromLong(ImGui::ResetButton(id, modified != 0, width, abutting != 0, nullptr, restore != 0));
    PGEE_CATCH
}

// ---- knobs ----------------------------------------------------------------------------------------

static PyObject* knob(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "v", "lo", "hi", "fmt", "radius", "wheel_step", "flags", NULL};
    const char *label, *fmt = "%.2f";
    float v, lo = 0.0f, hi = 1.0f, radius = 0.0f, step = 0.0f;
    int flags = 0;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sf|ffsffi", (char**)kwlist, &label, &v, &lo, &hi, &fmt, &radius, &step, &flags)) return NULL;
    PGEE_TRY pgee::enter(); bool c = ImGui::Knob(label, &v, lo, hi, fmt, radius, step, flags); return pgee::changed_float(c, v); PGEE_CATCH
}

static PyObject* rotary_dial(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "v", "lo", "hi", "fmt", "radius", "wheel_step", "flags", NULL};
    const char *label, *fmt = "%.2f";
    float v, lo = 0.0f, hi = 1.0f, radius = 0.0f, step = 0.0f;
    int flags = 0;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sf|ffsffi", (char**)kwlist, &label, &v, &lo, &hi, &fmt, &radius, &step, &flags)) return NULL;
    PGEE_TRY pgee::enter(); bool c = ImGui::RotaryDial(label, &v, lo, hi, fmt, radius, step, flags); return pgee::changed_float(c, v); PGEE_CATCH
}

static PyObject* knob_percent(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "v", "default", "lo", "hi", "fmt", "radius", "wheel_step", NULL};
    const char *label, *fmt = "%.0f%%";
    float v, dflt = 1.0f, lo = 0.0f, hi = 1.0f, radius = 0.0f, step = 0.01f;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sf|fffsff", (char**)kwlist, &label, &v, &dflt, &lo, &hi, &fmt, &radius, &step)) return NULL;
    PGEE_TRY pgee::enter(); bool c = ImGui::KnobPercent(label, &v, dflt, lo, hi, fmt, radius, step); return pgee::changed_float(c, v); PGEE_CATCH
}

static PyObject* knob_with_reset(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "v", "default", "lo", "hi", "fmt", "radius", "wheel_step", "reset_tooltip", "flags", NULL};
    const char *label, *fmt = "%.2f", *tip = nullptr;
    float v, dflt, lo, hi, radius = 0.0f, step = 0.0f;
    int flags = 0;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sffff|sffzi", (char**)kwlist, &label, &v, &dflt, &lo, &hi, &fmt, &radius, &step, &tip, &flags))
        return NULL;
    PGEE_TRY
        pgee::enter();
        bool c = ImGui::KnobWithReset(label, &v, dflt, lo, hi, fmt, radius, step, tip, flags);
        return pgee::changed_float(c, v);
    PGEE_CATCH
}

static PyObject* dimmer_knob(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "v", "lo_active", "hi", "default", "fmt", "radius", "wheel_step", "has_off_detente", "v_off", "flags", NULL};
    const char *label, *fmt = "%.0f%%";
    float v, lo = 0.05f, hi = 1.0f, dflt = 1.0f, radius = 0.0f, step = 0.02f, off = 0.0f;
    int detente = 1, flags = 0;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sf|fffsffpfi", (char**)kwlist, &label, &v, &lo, &hi, &dflt, &fmt, &radius, &step, &detente, &off, &flags))
        return NULL;
    PGEE_TRY
        pgee::enter();
        bool c = ImGui::DimmerKnob(label, &v, lo, hi, dflt, fmt, radius, step, detente != 0, off, flags);
        return pgee::changed_float(c, v);
    PGEE_CATCH
}

// ---- mouse wheel ----------------------------------------------------------------------------------

static PyObject* wheel(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"consume", NULL};
    int consume = 1;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "|p", (char**)kwlist, &consume)) return NULL;
    PGEE_TRY pgee::enter(); return PyFloat_FromDouble(ImGui::GetMouseWheelEither(consume != 0)); PGEE_CATCH
}

static PyObject* window_scrollable_y(PyObject*, PyObject*) {
    PGEE_TRY pgee::enter(); return PyBool_FromLong(ImGui::Contrib::IsCurrentWindowScrollableY()); PGEE_CATCH
}

static PyObject* set_mouse_wheel_auto_defeat(PyObject*, PyObject* args) {
    int on = 1;
    if (!PyArg_ParseTuple(args, "|p", &on)) return NULL;
    PGEE_TRY ImGui::SetMouseWheelAutoDefeat(on != 0); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* adjust_on_wheel(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"val", "lo", "hi", "step", "set_cursor", NULL};
    float v, lo, hi, step;
    int cursor = 1;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "ffff|p", (char**)kwlist, &v, &lo, &hi, &step, &cursor)) return NULL;
    PGEE_TRY pgee::enter(); bool c = ImGui::AdjustItemOnMouseWheel(&v, lo, hi, step, cursor != 0); return pgee::changed_float(c, v); PGEE_CATCH
}

static PyObject* cycle_on_wheel(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"idx", "count", "wrap", "natural_list_order", NULL};
    int idx, count, wrap = 0, natural = 1;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "ii|pp", (char**)kwlist, &idx, &count, &wrap, &natural)) return NULL;
    PGEE_TRY pgee::enter(); bool c = ImGui::CycleItemOnMouseWheel(&idx, count, wrap != 0, natural != 0); return pgee::changed_int(c, idx); PGEE_CATCH
}

// ---- dials and spinners ---------------------------------------------------------------------------

static ImU32 opt_u32(PyObject* c) {
    ImVec4 v;
    return pgee::opt_color(c, &v) ? ImGui::GetColorU32(v) : 0;      // 0: the widget's theme colour
}

#define DIAL(pyname, cxx)                                                                                  \
    static PyObject* pyname(PyObject*, PyObject* args, PyObject* kw) {                                     \
        static const char* kwlist[] = {"label", "fraction", "radius", "thickness", "colour", "bg_colour", "clockwise", NULL}; \
        const char* label; float f, r = 0.0f, t = -1.0f; PyObject *c = Py_None, *bg = Py_None; int cw = 1;  \
        if (!PyArg_ParseTupleAndKeywords(args, kw, "sf|ffOOp", (char**)kwlist, &label, &f, &r, &t, &c, &bg, &cw)) return NULL; \
        PGEE_TRY pgee::enter(); return PyBool_FromLong(ImGui::cxx(label, f, r, t, opt_u32(c), opt_u32(bg), cw != 0)); PGEE_CATCH \
    }
DIAL(radial_timer, RadialTimer)
DIAL(progress_dial, ProgressDial)

#define COUNTDOWN(pyname, cxx)                                                                             \
    static PyObject* pyname(PyObject*, PyObject* args, PyObject* kw) {                                     \
        static const char* kwlist[] = {"label", "current", "maximum", "radius", "thickness", "colour", "bg_colour", "clockwise", NULL}; \
        const char* label; float cur, mx, r = 0.0f, t = -1.0f; PyObject *c = Py_None, *bg = Py_None; int cw = 1; \
        if (!PyArg_ParseTupleAndKeywords(args, kw, "sff|ffOOp", (char**)kwlist, &label, &cur, &mx, &r, &t, &c, &bg, &cw)) return NULL; \
        PGEE_TRY pgee::enter(); return PyBool_FromLong(ImGui::cxx(label, cur, mx, r, t, opt_u32(c), opt_u32(bg), cw != 0)); PGEE_CATCH \
    }
COUNTDOWN(countdown_timer, CountdownTimer)
COUNTDOWN(countdown_dial, CountdownDial)

#define SPINNER(pyname, cxx)                                                                               \
    static PyObject* pyname(PyObject*, PyObject* args, PyObject* kw) {                                     \
        static const char* kwlist[] = {"label", "radius", "thickness", "colour", "speed", NULL};           \
        const char* label = "##spinner"; float r = 0.0f, t = -1.0f, speed = 1.0f; PyObject* c = Py_None;   \
        if (!PyArg_ParseTupleAndKeywords(args, kw, "|sffOf", (char**)kwlist, &label, &r, &t, &c, &speed)) return NULL; \
        PGEE_TRY pgee::enter(); return PyBool_FromLong(ImGui::cxx(label, r, t, opt_u32(c), speed)); PGEE_CATCH \
    }
SPINNER(spinner, Spinner)
SPINNER(activity_spinner, ActivitySpinner)

// ---- links (opened through Python's webbrowser: no shell) ------------------------------------------

static PyObject* open_url(PyObject*, PyObject* arg) {
    PGEE_TRY return PyBool_FromLong(pgee::open_url(pgee::str(arg))); PGEE_CATCH
}

static PyObject* text_link(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "url", NULL};
    const char *label, *url;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "ss", (char**)kwlist, &label, &url)) return NULL;
    PGEE_TRY
        pgee::enter();
        bool clicked = ImGui::TextLink(label);           // Dear ImGui's link look; ImGee adds the hand cursor
        ImGui::ShowLinkCursorOnHover();
        if (clicked) pgee::open_url(url);
        return PyBool_FromLong(clicked);
    PGEE_CATCH
}

static PyObject* external_text_link(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "url", NULL};
    const char *label, *url = nullptr;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|z", (char**)kwlist, &label, &url)) return NULL;
    PGEE_TRY
        pgee::enter();
        // No url to ImGee (it would open it itself, with system()): through pgee::open_url like every link.
        bool clicked = ImGui::ExternalTextLink(label, nullptr);
        if (clicked && url && *url) pgee::open_url(url);
        return PyBool_FromLong(clicked);
    PGEE_CATCH
}

static PyObject* button_link(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "url", "size", NULL};
    const char *label, *url = nullptr;
    PyObject* size = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|zO", (char**)kwlist, &label, &url, &size)) return NULL;
    PGEE_TRY
        pgee::enter();
        ImVec2 sz(0, 0);
        pgee::opt_vec2(size, &sz);
        bool clicked = ImGui::ButtonLink(label, sz);
        if (clicked && url) pgee::open_url(url);
        return PyBool_FromLong(clicked);
    PGEE_CATCH
}

static PyObject* small_button_link(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "url", NULL};
    const char *label, *url = nullptr;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|z", (char**)kwlist, &label, &url)) return NULL;
    PGEE_TRY
        pgee::enter();
        bool clicked = ImGui::SmallButtonLink(label);
        if (clicked && url) pgee::open_url(url);
        return PyBool_FromLong(clicked);
    PGEE_CATCH
}

// ---- pulldowns and anchored popups ------------------------------------------------------------------

static int anchor_arg(PyObject* o, int dflt) {
    if (!o || o == Py_None) return dflt;
    if (PyUnicode_Check(o)) {
        std::string s = pgee::str(o);
        if (s == "below") return ImGuiPopupAnchor_BelowItem;
        if (s == "above") return ImGuiPopupAnchor_AboveItem;
        if (s == "auto") return ImGuiPopupAnchor_Auto;
        PyErr_SetString(PyExc_ValueError, "anchor must be 'below', 'above' or 'auto'");
        throw pgee::PyError();
    }
    long v = PyLong_AsLong(o);
    if (v == -1 && PyErr_Occurred()) throw pgee::PyError();
    return (int)v;
}

static int align_arg(PyObject* o, int dflt) {
    if (!o || o == Py_None) return dflt;
    if (PyUnicode_Check(o)) {
        std::string s = pgee::str(o);
        if (s == "left") return ImGuiPopupAlign_Left;
        if (s == "right") return ImGuiPopupAlign_Right;
        if (s == "center") return ImGuiPopupAlign_Center;
        if (s == "auto") return ImGuiPopupAlign_Auto;
        PyErr_SetString(PyExc_ValueError, "align must be 'left', 'right', 'center' or 'auto'");
        throw pgee::PyError();
    }
    long v = PyLong_AsLong(o);
    if (v == -1 && PyErr_Occurred()) throw pgee::PyError();
    return (int)v;
}

static PyObject* select_pulldown(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "idx", "items", "tips", "width", "tips_markdown", "anchor", "align", "wrap", NULL};
    const char* label;
    int idx, md = 0, wrap = 0;
    PyObject *items, *tips = Py_None, *anchor = Py_None, *align = Py_None;
    float width = 0.0f;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "siO|OfpOOp", (char**)kwlist, &label, &idx, &items, &tips, &width, &md, &anchor, &align, &wrap))
        return NULL;
    PGEE_TRY
        pgee::enter();
        CStrings it(items), t(tips);
        ImGuiPopupAnchor a = (ImGuiPopupAnchor)anchor_arg(anchor, ImGuiPopupAnchor_BelowItem);
        ImGuiPopupAlign al = (ImGuiPopupAlign)align_arg(align, ImGuiPopupAlign_Left);
        bool c = md ? ImGui::SelectPulldownMD(label, &idx, it.ptr(), (int)it.p.size(), t.ptr(), width, a, al, wrap != 0)
                    : ImGui::SelectPulldown(label, &idx, it.ptr(), (int)it.p.size(), t.ptr(), width, a, al, wrap != 0);
        return pgee::changed_int(c, idx);
    PGEE_CATCH
}

static PyObject* open_popup_at_item(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"popup_id", "anchor", "align", "popup_flags", NULL};
    const char* id;
    PyObject *anchor = Py_None, *align = Py_None;
    int flags = 0;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|OOi", (char**)kwlist, &id, &anchor, &align, &flags)) return NULL;
    PGEE_TRY
        pgee::enter();
        bool r = ImGui::OpenPopupAtItem(id, (ImGuiPopupAnchor)anchor_arg(anchor, ImGuiPopupAnchor_Auto),
                                        (ImGuiPopupAlign)align_arg(align, ImGuiPopupAlign_Auto), flags);
        return PyBool_FromLong(r);
    PGEE_CATCH
}

static PyObject* begin_anchored_popup(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"popup_id", "flags", NULL};
    const char* id;
    int flags = 0;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|i", (char**)kwlist, &id, &flags)) return NULL;
    PGEE_TRY pgee::enter(); return PyBool_FromLong(ImGui::BeginAnchoredPopup(id, flags)); PGEE_CATCH
}

static PyObject* last_popup_height(PyObject*, PyObject* arg) {
    PGEE_TRY pgee::enter(); return PyFloat_FromDouble(ImGui::GetLastPopupHeight(pgee::str(arg).c_str())); PGEE_CATCH
}

static PyObject* last_popup_size(PyObject*, PyObject* arg) {
    PGEE_TRY
        pgee::enter();
        ImVec2 sz = ImGui::GetLastPopupSize(pgee::str(arg).c_str());
        return Py_BuildValue("(dd)", (double)sz.x, (double)sz.y);
    PGEE_CATCH
}

// ---- copy button, file dialogs, markdown button ------------------------------------------------------

// tooltip (ImGee 1.5.4): None, the built-in "Copy to Clipboard" / "Copied!" (yielding to a caller's own tooltip);
// "", none at all (not even "Copied!"); else a custom idle tooltip, still flashing "Copied!" on a click.
static PyObject* copy_button(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"str_id", "text", "duration", "size", "tooltip", NULL};
    const char *id, *text, *tooltip = nullptr;
    float duration = 1.5f;
    PyObject* size = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "ss|fOz", (char**)kwlist, &id, &text, &duration, &size, &tooltip))
        return NULL;
    PGEE_TRY
        pgee::enter();
        ImVec2 sz(0, 0);
        pgee::opt_vec2(size, &sz);
        return PyBool_FromLong(ImGui::CopyButton(id, text, duration, sz, tooltip));
    PGEE_CATCH
}

static PyObject* open_file_dialog(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"title", "is_open", "starting_dir", "extensions", NULL};
    const char *title, *dir = ".", *ext = nullptr;
    int open;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sp|sz", (char**)kwlist, &title, &open, &dir, &ext)) return NULL;
    PGEE_TRY
        pgee::enter();
        bool is_open = open != 0;
        std::string path;
        bool picked = ImGui::OpenFileDialog(title, &is_open, &path, dir, ext);
        return Py_BuildValue("(NNs#)", PyBool_FromLong(picked), PyBool_FromLong(is_open), path.data(), (Py_ssize_t)path.size());
    PGEE_CATCH
}

static PyObject* save_file_dialog(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"title", "is_open", "starting_dir", "default_filename", "extensions", NULL};
    const char *title, *dir = ".", *name = "", *ext = nullptr;
    int open;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sp|ssz", (char**)kwlist, &title, &open, &dir, &name, &ext)) return NULL;
    PGEE_TRY
        pgee::enter();
        bool is_open = open != 0;
        std::string path;
        bool picked = ImGui::SaveFileDialog(title, &is_open, &path, dir, name, ext);
        return Py_BuildValue("(NNs#)", PyBool_FromLong(picked), PyBool_FromLong(is_open), path.data(), (Py_ssize_t)path.size());
    PGEE_CATCH
}

static PyObject* button_md(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "markdown_tip", "tooltip_wrap_width", "size", NULL};
    const char *label, *tip = "";
    float wrap = 400.0f;
    PyObject* size = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|sfO", (char**)kwlist, &label, &tip, &wrap, &size)) return NULL;
    PGEE_TRY
        pgee::enter();
        ImVec2 sz(0, 0);
        pgee::opt_vec2(size, &sz);
        return PyBool_FromLong(ImGui::ButtonMD(label, tip, wrap, true, sz));
    PGEE_CATCH
}

// ---- link-style checkbox / radio / menu item, menu strips, copy-last-item, file picker ---------------

static PyObject* checkbox_link(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "v", NULL};
    const char* label;
    int v;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sp", (char**)kwlist, &label, &v)) return NULL;
    PGEE_TRY
        pgee::enter();
        bool b = v != 0;
        bool c = ImGui::CheckboxLink(label, &b);
        return pgee::changed_bool(c, b);
    PGEE_CATCH
}

static PyObject* mouse_wheel_checkbox(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "v", "wrap", "only_over_box", NULL};
    const char* label;
    int v, wrap = 0, over_box = 1;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sp|pp", (char**)kwlist, &label, &v, &wrap, &over_box)) return NULL;
    PGEE_TRY
        pgee::enter();
        bool b = v != 0;
        bool c = ImGui::MouseWheelCheckbox(label, &b, wrap != 0, over_box != 0);
        return pgee::changed_bool(c, b);
    PGEE_CATCH
}

static PyObject* toggle_item_on_mouse_wheel(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"v", "wrap", "only_over_box", "consume", NULL};
    int v, wrap = 0, over_box = 1, consume = 1;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "p|ppp", (char**)kwlist, &v, &wrap, &over_box, &consume)) return NULL;
    PGEE_TRY
        pgee::enter();
        bool b = v != 0;
        bool c = ImGui::ToggleItemOnMouseWheel(&b, wrap != 0, over_box != 0, consume != 0);
        return pgee::changed_bool(c, b);
    PGEE_CATCH
}

static PyObject* radio_button_link(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "active", NULL};
    const char* label;
    int active;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sp", (char**)kwlist, &label, &active)) return NULL;
    PGEE_TRY pgee::enter(); return PyBool_FromLong(ImGui::RadioButtonLink(label, active != 0)); PGEE_CATCH
}

static PyObject* menu_item_link(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "shortcut", "selected", "enabled", NULL};
    const char *label, *shortcut = nullptr;
    int selected = 0, enabled = 1;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|zpp", (char**)kwlist, &label, &shortcut, &selected, &enabled)) return NULL;
    PGEE_TRY
        pgee::enter();
        bool clicked = ImGui::MenuItemLink(label, shortcut, selected != 0, enabled != 0);
        return PyBool_FromLong(clicked);
    PGEE_CATCH
}

static PyObject* begin_menu_strip(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"str_id", "anchor", "align", "auto_same_line", "show_caret", "match_trigger_width", NULL};
    const char* id;
    PyObject *anchor = Py_None, *align = Py_None;
    int same_line = 1, caret = 1, match = 1;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|OOppp", (char**)kwlist, &id, &anchor, &align, &same_line, &caret, &match))
        return NULL;
    PGEE_TRY
        pgee::enter();
        ImGui::MenuStripConfig cfg;
        cfg.anchor = (ImGuiPopupAnchor)anchor_arg(anchor, ImGuiPopupAnchor_Auto);
        cfg.align = (ImGuiPopupAlign)align_arg(align, ImGuiPopupAlign_Auto);
        cfg.autoSameLine = same_line != 0;
        cfg.showCaret = caret != 0;
        cfg.matchTriggerWidth = match != 0;
        return PyBool_FromLong(ImGui::BeginMenuStrip(id, &cfg));     // (the strip keeps a copy of cfg)
    PGEE_CATCH
}

static PyObject* end_menu_strip(PyObject*, PyObject*) {
    PGEE_TRY pgee::enter(); ImGui::EndMenuStrip(); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* begin_strip_menu(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "tooltip_md", "enabled", "width", NULL};
    const char *label, *tip = nullptr;
    int enabled = 1;
    float width = 0.0f;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|zpf", (char**)kwlist, &label, &tip, &enabled, &width)) return NULL;
    PGEE_TRY pgee::enter(); return PyBool_FromLong(ImGui::BeginStripMenu(label, tip, enabled != 0, width)); PGEE_CATCH
}

static PyObject* end_strip_menu(PyObject*, PyObject*) {
    PGEE_TRY pgee::enter(); ImGui::EndStripMenu(); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* is_menu_strip_open(PyObject*, PyObject* arg) {
    PGEE_TRY pgee::enter(); return PyBool_FromLong(ImGui::IsMenuStripOpen(pgee::str(arg).c_str())); PGEE_CATCH
}

static PyObject* copy_last_item_button(PyObject*, PyObject* args, PyObject* kw) {      // tooltip: as copy_button's
    static const char* kwlist[] = {"str_id", "duration", "size", "tooltip", "fallback_text", NULL};
    const char *id, *tooltip = nullptr, *fallback = nullptr;
    float duration = 1.5f;
    PyObject* size = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|fOzz", (char**)kwlist, &id, &duration, &size, &tooltip, &fallback))
        return NULL;
    PGEE_TRY
        pgee::enter();
        ImVec2 sz(0, 0);
        pgee::opt_vec2(size, &sz);
        // fallback_text (ImGee v1.5.5): copied when the InputText's own text isn't available -- ImGui keeps it only
        // while the field is focused or was on the frame before.
        return PyBool_FromLong(ImGui::CopyLastItemButton(id, fallback, duration, sz, tooltip));
    PGEE_CATCH
}

static PyObject* file_picker_combo(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "current", "directory", "extensions", "flags", NULL};
    const char *label, *current, *dir, *ext = nullptr;
    int flags = 0;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "sss|zi", (char**)kwlist, &label, &current, &dir, &ext, &flags)) return NULL;
    PGEE_TRY
        pgee::enter();
        std::string cur(current);
        bool c = ImGui::FilePickerCombo(label, &cur, dir, ext, flags);
        return Py_BuildValue("(Ns#)", PyBool_FromLong(c), cur.data(), (Py_ssize_t)cur.size());
    PGEE_CATCH
}

static PyMethodDef methods[] = {
    {"toggle_button", KW(toggle_button), "toggle_button(label, state, size=None, tooltips=None, allow_mouse_wheel=True) -> (changed, state)"},
    {"toggle_buttons", KW(toggle_buttons), "toggle_buttons(label, value, label_off, label_on, size=None, tooltips=None, allow_mouse_wheel=True) -> (changed, value): a two-segment selector"},
    {"slider_with_reset", KW(slider_with_reset), "slider_with_reset(label, v, lo, hi, default, wheel_step=0.01, fmt='%.3f', reset_tooltip=None, flags=0) -> (changed, v)"},
    {"slider_int_with_reset", KW(slider_int_with_reset), "slider_int_with_reset(label, v, lo, hi, default, wheel_step=1, fmt='%d', reset_tooltip=None, flags=0) -> (changed, v)"},
    {"percent_slider", KW(percent_slider), "percent_slider(label, v, default=None, wheel_step=0.01, fmt='%.0f%%', reset_tooltip=None, lo=0, hi=1) -> (changed, v); a reset button when default is given"},
    {"drag_int_with_reset", KW(drag_int_with_reset), "drag_int_with_reset(label, v, default, speed=1.0, lo=0, hi=0, fmt='%d', wheel_step=0, reset_tooltip=None, flags=0) -> (changed, v): drag_with_reset for an int"},
    {"drag_with_reset", KW(drag_with_reset), "drag_with_reset(label, v, default, speed=1.0, lo=0, hi=0, fmt='%.3f', wheel_step=0, reset_tooltip=None, flags=0) -> (changed, v)"},
    {"combo_with_reset", KW(combo_with_reset), "combo_with_reset(label, current, default, items, tooltips=None, wrap=False, reset_tooltip=None, max_height_in_items=-1) -> (changed, current)"},
    {"reset_button", KW(reset_button), "reset_button(btn_id, modified=True, width=0.0, abutting=False, restore=False) -> clicked"},
    {"knob", KW(knob), "knob(label, v, lo=0.0, hi=1.0, fmt='%.2f', radius=0.0, wheel_step=0.0, flags=0) -> (changed, v): a 270-degree rotary knob"},
    {"rotary_dial", KW(rotary_dial), "rotary_dial(label, v, lo=0.0, hi=1.0, fmt='%.2f', radius=0.0, wheel_step=0.0, flags=0) -> (changed, v)"},
    {"knob_percent", KW(knob_percent), "knob_percent(label, v, default=1.0, lo=0.0, hi=1.0, fmt='%.0f%%', radius=0.0, wheel_step=0.01) -> (changed, v)"},
    {"knob_with_reset", KW(knob_with_reset), "knob_with_reset(label, v, default, lo, hi, fmt='%.2f', radius=0.0, wheel_step=0.0, reset_tooltip=None, flags=0) -> (changed, v)"},
    {"dimmer_knob", KW(dimmer_knob), "dimmer_knob(label, v, lo_active=0.05, hi=1.0, default=1.0, fmt='%.0f%%', radius=0.0, wheel_step=0.02, has_off_detente=True, v_off=0.0, flags=0) -> (changed, v)"},
    {"wheel", KW(wheel), "wheel(consume=True) -> float: this frame's wheel (vertical, else horizontal); 0 in a scrolling window"},
    {"window_scrollable_y", window_scrollable_y, METH_NOARGS, "Does the current window (or a parent child window) scroll vertically?"},
    {"set_mouse_wheel_auto_defeat", set_mouse_wheel_auto_defeat, METH_VARARGS, "set_mouse_wheel_auto_defeat(enable=True): in scrolling windows the wheel scrolls instead of adjusting"},
    {"adjust_on_wheel", KW(adjust_on_wheel), "adjust_on_wheel(val, lo, hi, step, set_cursor=True) -> (changed, val): the wheel over the preceding item changes val"},
    {"cycle_on_wheel", KW(cycle_on_wheel), "cycle_on_wheel(idx, count, wrap=False, natural_list_order=True) -> (changed, idx): the wheel over the preceding item cycles idx (0-based)"},
    {"radial_timer", KW(radial_timer), "radial_timer(label, fraction, radius=0, thickness=-1, colour=None, bg_colour=None, clockwise=True) -> hovered"},
    {"progress_dial", KW(progress_dial), "progress_dial(label, fraction, radius=0, thickness=-1, colour=None, bg_colour=None, clockwise=True) -> hovered"},
    {"countdown_timer", KW(countdown_timer), "countdown_timer(label, current, maximum, radius=0, thickness=-1, colour=None, bg_colour=None, clockwise=True) -> hovered"},
    {"countdown_dial", KW(countdown_dial), "countdown_dial(label, current, maximum, radius=0, thickness=-1, colour=None, bg_colour=None, clockwise=True) -> hovered"},
    {"spinner", KW(spinner), "spinner(label='##spinner', radius=0, thickness=-1, colour=None, speed=1.0)"},
    {"activity_spinner", KW(activity_spinner), "activity_spinner(label='##spinner', radius=0, thickness=-1, colour=None, speed=1.0)"},
    {"open_url", open_url, METH_O, "open_url(url) -> bool: open in the system browser (Python's webbrowser; no shell)"},
    {"external_text_link", KW(external_text_link), "external_text_link(label, url=None) -> clicked: a hyperlink with a trailing external-link icon; clicking opens url"},
    {"text_link", KW(text_link), "text_link(label, url) -> clicked: a hyperlink; clicking opens url"},
    {"button_link", KW(button_link), "button_link(label, url=None, size=None) -> clicked: a button with a hand cursor; opens url when given"},
    {"small_button_link", KW(small_button_link), "small_button_link(label, url=None) -> clicked"},
    {"select_pulldown", KW(select_pulldown), "select_pulldown(label, idx, items, tips=None, width=0.0, tips_markdown=False, anchor='below', align='left', wrap=False) -> (changed, idx)"},
    {"open_popup_at_item", KW(open_popup_at_item), "open_popup_at_item(popup_id, anchor='auto', align='auto', popup_flags=0): open a popup anchored to the preceding item"},
    {"begin_anchored_popup", KW(begin_anchored_popup), "begin_anchored_popup(popup_id, flags=0) -> bool; close with imgui.end_popup() when True"},
    {"last_popup_height", last_popup_height, METH_O, "last_popup_height(popup_id) -> float"},
    {"last_popup_size", last_popup_size, METH_O, "last_popup_size(popup_id) -> (width, height): (0, 0) until the popup has been drawn"},
    {"copy_button", KW(copy_button), "copy_button(str_id, text, duration=1.5, size=None, tooltip=None) -> clicked: copies text to the clipboard, "
     "with feedback. tooltip: None, the built-in one; '', none; else a custom one"},
    {"open_file_dialog", KW(open_file_dialog), "open_file_dialog(title, is_open, starting_dir='.', extensions=None) -> (picked, is_open, path)"},
    {"save_file_dialog", KW(save_file_dialog), "save_file_dialog(title, is_open, starting_dir='.', default_filename='', extensions=None) -> (picked, is_open, path)"},
    {"button_md", KW(button_md), "button_md(label, markdown_tip='', tooltip_wrap_width=400.0, size=None) -> clicked: a button with a Markdown tooltip"},
    {"mouse_wheel_checkbox", KW(mouse_wheel_checkbox), "mouse_wheel_checkbox(label, v, wrap=False, only_over_box=True) -> (changed, v): a checkbox the wheel also toggles (up checks, down clears; wrap: every notch flips)"},
    {"toggle_item_on_mouse_wheel", KW(toggle_item_on_mouse_wheel), "toggle_item_on_mouse_wheel(v, wrap=False, only_over_box=True, consume=True) -> (changed, v): the wheel over the preceding item toggles v"},
    {"checkbox_link", KW(checkbox_link), "checkbox_link(label, v) -> (changed, v): a checkbox with the hand cursor"},
    {"radio_button_link", KW(radio_button_link), "radio_button_link(label, active) -> clicked: a radio button with the hand cursor"},
    {"menu_item_link", KW(menu_item_link), "menu_item_link(label, shortcut=None, selected=False, enabled=True) -> clicked"},
    {"begin_menu_strip", KW(begin_menu_strip), "begin_menu_strip(str_id, anchor='auto', align='auto', auto_same_line=True, show_caret=True, match_trigger_width=True) -> bool; end_menu_strip() when True"},
    {"end_menu_strip", end_menu_strip, METH_NOARGS, "end_menu_strip()"},
    {"begin_strip_menu", KW(begin_strip_menu), "begin_strip_menu(label, tooltip_md=None, enabled=True, width=0.0) -> bool; end_strip_menu() when True"},
    {"end_strip_menu", end_strip_menu, METH_NOARGS, "end_strip_menu()"},
    {"is_menu_strip_open", is_menu_strip_open, METH_O, "is_menu_strip_open(str_id) -> bool: a menu of that strip is open"},
    {"copy_last_item_button", KW(copy_last_item_button), "copy_last_item_button(str_id, duration=1.5, size=None, tooltip=None, fallback_text=None) -> clicked: copies the preceding "
     "InputText's text, or fallback_text when ImGui no longer has it (the field isn't focused). tooltip: as copy_button's"},
    {"file_picker_combo", KW(file_picker_combo), "file_picker_combo(label, current, directory, extensions=None, flags=0) -> (changed, current): a combo of the files in directory"},
    {NULL, NULL, 0, NULL}
};

int pgee_init_widgets(PyObject* m) {
    if (PyModule_AddFunctions(m, methods) < 0) return -1;
    static const struct { const char* n; int v; } K[] = {
        {"KNOB_NONE", ImGuiKnobFlags_None}, {"KNOB_NO_INPUT", ImGuiKnobFlags_NoInput},
        {"KNOB_NO_DETENTE", ImGuiKnobFlags_NoDetente}, {"KNOB_SHOW_TICKS", ImGuiKnobFlags_ShowTicks},
        {"KNOB_VALUE_BELOW", ImGuiKnobFlags_ValueBelow}, {"KNOB_NO_VALUE_TEXT", ImGuiKnobFlags_NoValueText},
        {"KNOB_CURSOR_HAND", ImGuiKnobFlags_CursorHand},
        {"POPUP_ANCHOR_BELOW", ImGuiPopupAnchor_BelowItem}, {"POPUP_ANCHOR_ABOVE", ImGuiPopupAnchor_AboveItem},
        {"POPUP_ANCHOR_AUTO", ImGuiPopupAnchor_Auto}, {"POPUP_ALIGN_LEFT", ImGuiPopupAlign_Left},
        {"POPUP_ALIGN_RIGHT", ImGuiPopupAlign_Right}, {"POPUP_ALIGN_CENTER", ImGuiPopupAlign_Center},
        {"POPUP_ALIGN_AUTO", ImGuiPopupAlign_Auto},
    };
    for (const auto& k : K)
        if (PyModule_AddIntConstant(m, k.n, k.v) < 0) return -1;
    return 0;
}
