// _imgui.imgee: the module -- shared helpers, ImGee's per-context state, and the submodules
// (themes, badges, icons, widgets, tooltip, markdown, typography, viewer, demo).
//
// ImGee is compiled into _imgui together with the ImGui it draws with, so it simply calls ImGui.
// What this file adds is lifecycle and safety:
//   * ImGee keeps state per ImGui context (each xp_imgui window has one). On a context's first use
//     an ImGui shutdown hook is registered on it; DestroyContext() runs it and all of that
//     context's ImGee state is dropped (see on_context_shutdown). No host involvement is needed.
//   * ImGee's ways out of the process (links, remote images) are redirected (see common.h).
#include "common.h"

#include <algorithm>
#include <array>
#include <cctype>
#include <cerrno>
#include <map>
#include <set>

static PyObject* g_imgui = nullptr;           // XPPython3's imgui (_imgui.imgui)
static PyObject* g_ImVec2 = nullptr;
static PyObject* g_ImVec4 = nullptr;
static PyObject* g_webbrowser = nullptr;      // looked up per call, so webbrowser.open can be replaced
static PyObject* g_xp_log = nullptr;          // XPPython3.xp.log, imported on first use
static bool g_xp_log_tried = false;

PyObject* pgee::imgui_module() { return g_imgui; }

// ---- links, and ImGee's other ways out of the process -------------------------------------------

// Local documents a link may open: things a viewer shows, never something that runs.
static bool is_document(const std::string& path) {
    static const char* const EXTS[] = {"pdf", "txt", "md", "markdown", "html", "htm", "png", "jpg", "jpeg",
                                       "gif", "svg", "csv", "json", "log", "rtf"};
    size_t dot = path.rfind('.');
    size_t sep = path.find_last_of("/\\");
    if (dot == std::string::npos || (sep != std::string::npos && dot < sep)) return false;
    std::string ext = path.substr(dot + 1);
    std::transform(ext.begin(), ext.end(), ext.begin(), [](unsigned char c) { return (char)std::tolower(c); });
    for (const char* e : EXTS)
        if (ext == e) return true;
    return false;
}

// Web pages open in the browser; a local path (or file:// URL) only if it is a document; anything
// else (another scheme, a program, a folder) is refused with a log line.
bool pgee::open_url(const std::string& target) {
    std::string url = target;
    bool web = url.rfind("http://", 0) == 0 || url.rfind("https://", 0) == 0;
    if (!web) {
        std::string path = url.rfind("file://", 0) == 0 ? url.substr(7) : url;
        bool other_scheme = path.find("://") != std::string::npos
            || (path.find(':') != std::string::npos && path.find(':') > 1);     // "mailto:", not "C:"
        if (other_scheme || !is_document(path)) {
            log(("[imgee] link not opened (only web pages and documents open): " + target).c_str());
            return false;
        }
        url = "file://" + path;
    }
    if (!g_webbrowser) return false;
    PyObject* r = PyObject_CallMethod(g_webbrowser, "open", "s", url.c_str());
    if (!r) { report_callback_error("open_url"); return false; }
    bool ok = PyObject_IsTrue(r) == 1;
    Py_DECREF(r);
    return ok;
}

// macOS / Linux: ImGee's OpenURL builds `open "<target>" &` or `xdg-open "<target>" &`. Take the
// target from between the first and last double quote and open it without a shell.
int pgee_safe_system(const char* command) {
    if (!command) return 0;                                 // "is a shell available?" -> no
    std::string cmd(command);
    size_t a = cmd.find('"'), b = cmd.rfind('"');
    if (a == std::string::npos || b == std::string::npos || b <= a + 1) return 1;
    return pgee::open_url(cmd.substr(a + 1, b - a - 1)) ? 0 : 1;
}

// macOS / Linux: remote image fetching (curl through popen) is not available.
FILE* pgee_no_popen(const char*, const char*) { errno = ENOSYS; return nullptr; }

#if defined(_WIN32)
// Windows: ImGee looks up ShellExecuteA (links) and WinINet (remote images) with GetProcAddress.
static HINSTANCE WINAPI pgee_ShellExecuteA(HWND, LPCSTR, LPCSTR file, LPCSTR, LPCSTR, INT) {
    bool ok = file && pgee::open_url(file);
    return (HINSTANCE)(INT_PTR)(ok ? 33 : 2);               // > 32 is success; 2 = ERROR_FILE_NOT_FOUND
}

FARPROC WINAPI pgee_GetProcAddress(HMODULE module, LPCSTR name) {
    if (HIWORD((ULONG_PTR)name) != 0) {                    // a name, not an ordinal
        if (strcmp(name, "ShellExecuteA") == 0) return (FARPROC)&pgee_ShellExecuteA;
        if (strncmp(name, "Internet", 8) == 0) return nullptr;
    }
    return GetProcAddress(module, name);                    // (not the macro: common.h #undef'd it)
}
#endif

// ---- helpers ------------------------------------------------------------------------------------

void pgee::log(const char* msg) {
    if (!g_xp_log_tried) {                                  // optional: plain stderr outside X-Plane
        g_xp_log_tried = true;
        PyObject* xp = PyImport_ImportModule("XPPython3.xp");
        if (xp) { g_xp_log = PyObject_GetAttrString(xp, "log"); Py_DECREF(xp); }
        PyErr_Clear();
    }
    if (g_xp_log) {
        PyObject* r = PyObject_CallFunction(g_xp_log, "s", msg);
        if (r) { Py_DECREF(r); return; }
        PyErr_Clear();
    }
    PySys_WriteStderr("%s\n", msg);
}

void pgee::report_callback_error(const char* where) {
    PyObject *t, *v, *tb;
    PyErr_Fetch(&t, &v, &tb);
    PyErr_NormalizeException(&t, &v, &tb);
    PyObject* mod = PyImport_ImportModule("traceback");
    PyObject* lines = mod ? PyObject_CallMethod(mod, "format_exception", "OOO", t ? t : Py_None, v ? v : Py_None,
                                                tb ? tb : Py_None) : nullptr;
    PyObject* sep = PyUnicode_FromString("");
    PyObject* text = (lines && sep) ? PyUnicode_Join(sep, lines) : nullptr;
    std::string msg = std::string("[imgee ") + where + "] " + (text ? PyUnicode_AsUTF8(text) : "error in a Python callback");
    PyErr_Clear();
    Py_XDECREF(text); Py_XDECREF(sep); Py_XDECREF(lines); Py_XDECREF(mod);
    Py_XDECREF(t); Py_XDECREF(v); Py_XDECREF(tb);
    log(msg.c_str());
}

static float attr_float(PyObject* o, const char* name) {
    PyObject* v = PyObject_GetAttrString(o, name);
    if (!v) throw pgee::PyError();
    double d = PyFloat_AsDouble(v);
    Py_DECREF(v);
    if (d == -1.0 && PyErr_Occurred()) throw pgee::PyError();
    return (float)d;
}

static float seq_float(PyObject* seq, Py_ssize_t i) {
    PyObject* v = PySequence_GetItem(seq, i);
    if (!v) throw pgee::PyError();
    double d = PyFloat_AsDouble(v);
    Py_DECREF(v);
    if (d == -1.0 && PyErr_Occurred()) throw pgee::PyError();
    return (float)d;
}

ImVec2 pgee::vec2(PyObject* o) {
    if (PyObject_TypeCheck(o, (PyTypeObject*)g_ImVec2)) return ImVec2(attr_float(o, "x"), attr_float(o, "y"));
    if (PySequence_Check(o) && !PyUnicode_Check(o) && PySequence_Size(o) == 2) return ImVec2(seq_float(o, 0), seq_float(o, 1));
    PyErr_Clear();
    PyErr_Format(PyExc_TypeError, "expected an ImVec2 or (x, y), not %.100s", Py_TYPE(o)->tp_name);
    throw PyError();
}

bool pgee::opt_vec2(PyObject* o, ImVec2* out) {
    if (!o || o == Py_None) return false;
    *out = vec2(o);
    return true;
}

ImVec4 pgee::color(PyObject* o) {
    if (PyObject_TypeCheck(o, (PyTypeObject*)g_ImVec4))
        return ImVec4(attr_float(o, "x"), attr_float(o, "y"), attr_float(o, "z"), attr_float(o, "w"));
    if (PyLong_Check(o)) {
        unsigned long c = PyLong_AsUnsignedLongMask(o);
        if (PyErr_Occurred()) throw PyError();
        return ImGui::ColorConvertU32ToFloat4((ImU32)c);
    }
    if (PySequence_Check(o) && !PyUnicode_Check(o)) {
        Py_ssize_t n = PySequence_Size(o);
        if (n == 3 || n == 4)
            return ImVec4(seq_float(o, 0), seq_float(o, 1), seq_float(o, 2), n == 4 ? seq_float(o, 3) : 1.0f);
    }
    PyErr_Clear();
    PyErr_Format(PyExc_TypeError, "expected a colour (ImVec4, (r, g, b[, a]) or ImU32), not %.100s", Py_TYPE(o)->tp_name);
    throw PyError();
}

bool pgee::opt_color(PyObject* o, ImVec4* out) {
    if (!o || o == Py_None) return false;
    *out = color(o);
    return true;
}

std::string pgee::str(PyObject* o) {
    Py_ssize_t n;
    const char* s = PyUnicode_Check(o) ? PyUnicode_AsUTF8AndSize(o, &n) : nullptr;
    if (!s) {
        if (!PyErr_Occurred()) PyErr_Format(PyExc_TypeError, "expected a str, not %.100s", Py_TYPE(o)->tp_name);
        throw PyError();
    }
    return std::string(s, (size_t)n);
}

std::vector<std::string> pgee::strings(PyObject* seq) {
    PyObject* fast = PySequence_Fast(seq, "expected a sequence of str");
    if (!fast) throw PyError();
    std::vector<std::string> out;
    Py_ssize_t n = PySequence_Fast_GET_SIZE(fast);
    try {
        for (Py_ssize_t i = 0; i < n; i++) out.push_back(str(PySequence_Fast_GET_ITEM(fast, i)));
    } catch (...) { Py_DECREF(fast); throw; }
    Py_DECREF(fast);
    return out;
}

ImGuiID pgee::id(PyObject* o) {
    if (PyUnicode_Check(o)) return ImGui::GetID(str(o).c_str());
    unsigned long v = PyLong_AsUnsignedLongMask(o);
    if (PyErr_Occurred()) throw PyError();
    return (ImGuiID)v;
}

PyObject* pgee::new_vec2(const ImVec2& v) { return PyObject_CallFunction(g_ImVec2, "dd", (double)v.x, (double)v.y); }
PyObject* pgee::new_vec4(const ImVec4& v) {
    return PyObject_CallFunction(g_ImVec4, "dddd", (double)v.x, (double)v.y, (double)v.z, (double)v.w);
}
PyObject* pgee::changed_float(bool c, float v) { return Py_BuildValue("(Nd)", PyBool_FromLong(c), (double)v); }
PyObject* pgee::changed_int(bool c, int v) { return Py_BuildValue("(Ni)", PyBool_FromLong(c), v); }
PyObject* pgee::changed_bool(bool c, bool v) { return Py_BuildValue("(NN)", PyBool_FromLong(c), PyBool_FromLong(v)); }

// ---- per-context state ----------------------------------------------------------------------------
// ImGee keeps its 13 font roles in one global table, but fonts belong to a context's atlas: the
// table is saved and restored per context. Everything else ImGee keeps per context is dropped by
// the shutdown hook below.

typedef std::array<ImFont*, (size_t)ImGui::ImFontRole::Count> RoleTable;
static std::map<ImGuiContext*, RoleTable> g_roles;
static ImGuiContext* g_last_ctx = nullptr;
static std::set<ImGuiContext*> g_hooked;           // contexts with our shutdown hook

static void forget_context_fonts(ImGuiContext* ctx) {
    g_roles.erase(ctx);
    if (ctx == g_last_ctx) {
        for (size_t i = 0; i < (size_t)ImGui::ImFontRole::Count; i++)
            ImGui::Detail::GetFontRoleSlot((ImGui::ImFontRole)i) = nullptr;
        g_last_ctx = nullptr;
    }
}

template <class Map> static void erase_ctx_keys(Map& m, ImGuiContext* ctx) {   // keys {ctx, id}
    for (auto it = m.begin(); it != m.end();)
        it = (it->first.ctx == ctx) ? m.erase(it) : std::next(it);
}

// ImGuiContextHookType_Shutdown: called by DestroyContext() with `ctx` current, before ImGui frees
// anything. Drops every piece of ImGee state that belongs to the context.
static void on_context_shutdown(ImGuiContext* ctx, ImGuiContextHook*) {
    pgee::forget_context_images(ctx);
    pgee::forget_context_tooltips(ctx);
    forget_context_fonts(ctx);
    namespace TD = ImGui::TimedTooltip::Detail;
    TD::GetActiveTooltipIdStackMap().erase(ctx);
    ImGui::TimedTooltip::GetTooltipStateMap().clear();       // the current (= dying) context's map
    erase_ctx_keys(ImGui::Detail::GetPopupStateMap(), ctx);
    erase_ctx_keys(ImGui::Detail::GetMenuStripStateMap(), ctx);
    ImGui::Detail::GetActiveMenuStripStackMap().erase(ctx);
    ImGui::Detail::LinkClickToggleState& lc = ImGui::Detail::GetLinkClickToggleState();
    if (lc.context == ctx || lc.menu_active_context == ctx || lc.wheel_latch_context == ctx)
        lc = ImGui::Detail::LinkClickToggleState();
    pgee::forget_context_demo(ctx);
    g_hooked.erase(ctx);
}

// ImGee's Markdown renderer takes its bold, italic, mono and heading fonts from MarkdownConfig only, never
// from the font roles, and with no default config it renders with a MarkdownConfig{} that has none: every
// **bold**, *italic* and # heading came out in the body font. So the default config carries the current
// window's EXPLICITLY assigned roles (not GetFont(), whose fallback can pick an arbitrary atlas slot);
// an unassigned role leaves its field null, as before. Refreshed on every enter(): set_font_role() may
// have changed a role since the last call.
static void sync_markdown_fonts() {
    static ImGui::MarkdownConfig cfg;
    using R = ImGui::ImFontRole;
    auto slot = [](R r) { return ImGui::Detail::GetFontRoleSlot(r); };
    auto first = [](ImFont* a, ImFont* b) { return a ? a : b; };
    cfg.regularFont = slot(R::Regular);
    cfg.boldFont = slot(R::Bold);
    cfg.italicFont = slot(R::Italic);
    cfg.boldItalicFont = slot(R::BoldItalic);
    cfg.monoFont = slot(R::Monospace);
    cfg.h1Font = first(slot(R::Heading1), slot(R::BoldLarge));
    cfg.h2Font = first(slot(R::Heading2), slot(R::Title));
    cfg.h3Font = first(slot(R::Heading3), cfg.boldFont);
    cfg.headingFormats[0].font = cfg.h1Font;
    cfg.headingFormats[1].font = cfg.h2Font;
    cfg.headingFormats[2].font = cfg.h3Font;
    // Hover tooltips on Markdown links and images: ImGee calls MarkdownConfig::tooltipCallback only when it is
    // set, and it defaults to NULL. Its own default shows an image's alt text (v1.5.3+), "Jump to section" for
    // #anchors, "Open document" for file:/local:/.pdf links and "Open in browser" + the URL for web links, in a
    // stationary TimedTooltip.
    cfg.tooltipCallback = &ImGui::defaultMarkdownTooltipCallback;
    ImGui::SetDefaultMarkdownConfig(&cfg);
}

void pgee::enter() {
    ImGuiContext* ctx = ImGui::GetCurrentContext();
    if (ctx == g_last_ctx) { sync_markdown_fonts(); return; }
    if (!ctx) { PyErr_SetString(PyExc_RuntimeError, "imgee: no current ImGui context"); throw PyError(); }
    if (g_hooked.insert(ctx).second) {
        ImGuiContextHook hook;
        hook.Type = ImGuiContextHookType_Shutdown;
        hook.Callback = &on_context_shutdown;
        ImGui::AddContextHook(ctx, &hook);
    }
    RoleTable cur;
    for (size_t i = 0; i < cur.size(); i++) cur[i] = ImGui::Detail::GetFontRoleSlot((ImGui::ImFontRole)i);
    if (g_last_ctx) g_roles[g_last_ctx] = cur;
    auto it = g_roles.find(ctx);
    for (size_t i = 0; i < cur.size(); i++)
        ImGui::Detail::GetFontRoleSlot((ImGui::ImFontRole)i) = (it != g_roles.end()) ? it->second[i] : nullptr;
    g_last_ctx = ctx;
    sync_markdown_fonts();
}

// Diagnostic: how many contexts have ImGee state (for tests: windows deleted -> 0).
static PyObject* live_contexts(PyObject*, PyObject*) { return PyLong_FromSize_t(g_hooked.size()); }

// ImGee v1.5.5: its widgets' hover cursors (hand, resize, ...). One switch for the process -- every
// window, every plugin -- not per ImGui context.
static PyObject* set_dynamic_cursors_enabled(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"enabled", NULL};
    int enabled = 1;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "|p", (char**)kwlist, &enabled)) return NULL;
    ImGui::SetDynamicCursorsEnabled(enabled != 0);
    Py_RETURN_NONE;
}

static PyObject* get_dynamic_cursors_enabled(PyObject*, PyObject*) {
    return PyBool_FromLong(ImGui::GetDynamicCursorsEnabled());
}

// ---- the module -----------------------------------------------------------------------------------

typedef int (*init_fn)(PyObject*);
static const struct { const char* name; init_fn fn; const char* doc; } SUBMODULES[] = {
    {"themes", pgee_init_themes, "Color themes: ImGee's Charcoal, Rusty and Paper Light, and Dear ImGui's own."},
    {"badges", pgee_init_badges, "Badge, Pill and Kbd (key cap) widgets."},
    {"icons", pgee_init_icons, "ImGee's procedural vector icons."},
    {"tooltip", pgee_init_tooltip, "TimedTooltip: stationary, dwell-timed tooltips (plain text and Markdown)."},
    {"markdown", pgee_init_markdown, "ImGee's Markdown renderer: CommonMark, GFM tables, callouts, inline tags."},
    {"typography", pgee_init_typography, "Semantic font roles and StyledText."},
    {"widgets", pgee_init_widgets, "Toggles, knobs, sliders/combos/drags with reset, wheel helpers, dials, links, popups."},
    {"viewer", pgee_init_viewer, "DocumentViewer and the zoomable viewport."},
    {"demo", pgee_init_demo, "ImGee's interactive showcase (every feature, in tabs)."},
};

static PyMethodDef module_methods[] = {
    {"live_contexts", live_contexts, METH_NOARGS,
     "Diagnostic: the number of ImGui contexts imgee currently keeps state for."},
    {"set_dynamic_cursors_enabled", PGEE_KW set_dynamic_cursors_enabled, METH_VARARGS | METH_KEYWORDS,
     "set_dynamic_cursors_enabled(enabled=True): ImGee widgets' hover cursors on or off -- for every window (one global switch)."},
    {"get_dynamic_cursors_enabled", get_dynamic_cursors_enabled, METH_NOARGS,
     "get_dynamic_cursors_enabled() -> bool: are ImGee widgets' hover cursors on?"},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef moduledef = {
    PyModuleDef_HEAD_INIT, "_imgui.imgee",
    "ImGee for XPPython3's ImGui (internal: import XPPython3.xp_imgui.imgee instead).", -1, module_methods,
};

PyObject* pgee_create_module(PyObject* imgui_module) {
    g_imgui = imgui_module;
    Py_INCREF(g_imgui);
    if (!(g_ImVec2 = PyObject_GetAttrString(g_imgui, "ImVec2")) || !(g_ImVec4 = PyObject_GetAttrString(g_imgui, "ImVec4")))
        return NULL;
    if (!(g_webbrowser = PyImport_ImportModule("webbrowser"))) return NULL;

    PyObject* m = PyModule_Create(&moduledef);
    if (!m) return NULL;
    if (PyModule_AddStringConstant(m, "IMGEE_VERSION", IMGEE_VERSION) < 0
        || PyModule_AddIntConstant(m, "IMGEE_VERSION_NUM", IMGEE_VERSION_NUM) < 0) { Py_DECREF(m); return NULL; }
    for (const auto& s : SUBMODULES) {
        std::string full = std::string("_imgui.imgee.") + s.name;
        PyObject* sub = PyModule_New(full.c_str());
        if (!sub || PyModule_AddStringConstant(sub, "__doc__", s.doc) < 0 || s.fn(sub) < 0
            || PyModule_AddObject(m, s.name, sub) < 0) {    // steals sub on success
            Py_XDECREF(sub);
            Py_DECREF(m);
            return NULL;
        }
    }
    return m;
}
