// _imgui.imgee.demo: ImGee's interactive showcase (imgee_demo.h) -- every ImGee feature, in tabs,
// as ImGui's own show_demo_window() shows ImGui's.
//
//     from XPPython3.xp_imgui.imgee import demo
//     demo.show_demo_content()            # inside an xp_imgui window's draw callback
//
// show_demo_content() fills the current window (best in an xp_imgui window, which is one ImGui
// window); show_demo_window() opens its own ImGui window inside it, as ImGui's demo does.
#define IMGEE_BINDING_DEMO
#include "common.h"

void pgee::forget_context_demo(ImGuiContext* ctx) {
    auto& m = ImGeeDemoDetail::GetDemoStateMap();
    for (auto it = m.begin(); it != m.end();)
        it = (it->first.ctx == ctx) ? m.erase(it) : std::next(it);
}

// tab: 0..7 selects that tab of the showcase for this call (pass it once to switch, or every frame
// to keep it there); -1 leaves the user's choice. host_supports_transparency (ImGee v1.5.5): False
// (e.g., a popped-out window) draws the showcase on an opaque backdrop instead of its "glass" one.
static PyObject* show_demo_content(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"str_id", "tab", "host_supports_transparency", NULL};
    const char* str_id = "##ImGeeDemo";
    int tab = -1, transparency = 1;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "|sip", (char**)kwlist, &str_id, &tab, &transparency)) return NULL;
    PGEE_TRY
        pgee::enter();
        struct Forced {                                  // restored even if ImGui asserts
            int prev;
            explicit Forced(int t) : prev(ImGeeDemoDetail::GetForcedTabIndex()) { ImGeeDemoDetail::GetForcedTabIndex() = t; }
            ~Forced() { ImGeeDemoDetail::GetForcedTabIndex() = prev; }
        } forced(tab);
        ImGui::ShowImGeeDemoContent(str_id, transparency != 0);
        Py_RETURN_NONE;
    PGEE_CATCH
}

// show_demo_window(p_open=None): as imgui.show_demo_window -- with a bool, the window has a close
// box and the new value is returned; with None, no close box and None is returned.
static PyObject* show_demo_window(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"p_open", NULL};
    PyObject* p_open = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "|O", (char**)kwlist, &p_open)) return NULL;
    PGEE_TRY
        pgee::enter();
        if (p_open == Py_None) { ImGui::ShowImGeeDemoWindow(nullptr); Py_RETURN_NONE; }
        int v = PyObject_IsTrue(p_open);
        if (v < 0) return NULL;
        bool open = v != 0;
        ImGui::ShowImGeeDemoWindow(&open);
        return PyBool_FromLong(open);
    PGEE_CATCH
}

// set_tab / set_theme (ImGee v1.5.0): one-shot, applied by the NEXT show_demo_content / show_demo_window call.
// ImGee keeps the pending value in one global (not per window), so it goes to whichever showcase draws next.
static PyObject* set_tab(PyObject*, PyObject* arg) {
    long tab = PyLong_AsLong(arg);
    if (tab == -1 && PyErr_Occurred()) return NULL;
    if (tab < 0 || tab > 7) { PyErr_SetString(PyExc_ValueError, "set_tab: tab must be 0..7"); return NULL; }
    PGEE_TRY ImGui::SetImGeeDemoTab((int)tab); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* set_theme(PyObject*, PyObject* arg) {
    long theme = PyLong_AsLong(arg);
    if (theme == -1 && PyErr_Occurred()) return NULL;
    if (theme < 0 || theme > 4) {
        PyErr_SetString(PyExc_ValueError, "set_theme: theme must be 0..4 (Charcoal, Rusty, ImGui Dark, ImGui Classic, Paper Light)");
        return NULL;
    }
    PGEE_TRY ImGui::SetImGeeDemoTheme((int)theme); Py_RETURN_NONE; PGEE_CATCH
}

static PyMethodDef methods[] = {
    {"set_tab", set_tab, METH_O,
     "set_tab(tab): select showcase tab 0..7 on the next show_demo_content/show_demo_window (once; the user can still click tabs)."},
    {"set_theme", set_theme, METH_O,
     "set_theme(theme): apply showcase theme 0..4 (0 Charcoal, 1 Rusty, 2 ImGui Dark, 3 ImGui Classic, 4 Paper Light) on the next\n"
     "show_demo_content/show_demo_window (once); its theme picker and embedded DocumentViewer follow. It sets the window's ImGui style."},
    {"show_demo_content", PGEE_KW show_demo_content, METH_VARARGS | METH_KEYWORDS,
     "show_demo_content(str_id='##ImGeeDemo', tab=-1, host_supports_transparency=True): ImGee's showcase, in the current window;\n"
     "tab 0..7 selects a tab; host_supports_transparency=False (e.g., popped out) uses an opaque backdrop."},
    {"show_demo_window", PGEE_KW show_demo_window, METH_VARARGS | METH_KEYWORDS,
     "show_demo_window(p_open=None) -> bool | None: ImGee's showcase in its own ImGui window."},
    {NULL, NULL, 0, NULL}
};

int pgee_init_demo(PyObject* m) {
    if (PyModule_AddFunctions(m, methods) < 0) return -1;
    static const struct { const char* n; int v; } T[] = {      // set_theme(): ImGee's demo theme presets
        {"DEMO_THEME_CHARCOAL", 0}, {"DEMO_THEME_RUSTY", 1}, {"DEMO_THEME_IMGUI_DARK", 2},
        {"DEMO_THEME_IMGUI_CLASSIC", 3}, {"DEMO_THEME_PAPER_LIGHT", 4},
    };
    for (const auto& t : T)
        if (PyModule_AddIntConstant(m, t.n, t.v) < 0) return -1;
    return 0;
}
