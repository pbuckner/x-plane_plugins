// _imgui.imgee.badges (widgets/imgui_badges.h) and _imgui.imgee.icons (widgets/imgui_icons.h).
#include "common.h"

static PyObject* g_BadgeVariant = nullptr;      // IntEnum, created at init

// bg: a BadgeVariant, or a colour (ImVec4, (r, g, b[, a]), ImU32)
static void draw_badge(const std::string& text, PyObject* bg, PyObject* fg, float rounding, const char* icon) {
    int is_variant = (bg == nullptr || bg == Py_None) ? 1 : PyObject_IsInstance(bg, g_BadgeVariant);
    if (is_variant < 0) throw pgee::PyError();
    if (is_variant) {
        long v = (bg && bg != Py_None) ? PyLong_AsLong(bg) : 0;
        ImVec4 f;
        if (pgee::opt_color(fg, &f)) {           // a variant's background with an explicit text colour
            ImVec4 b, dflt;
            ImGui::Detail::GetBadgeColors((ImGui::ImGuiBadgeVariant)v, b, dflt);
            ImGui::Badge(text.c_str(), b, &f, rounding, (ImTextureID)0, ImVec2(0, 0), icon);
        } else {
            ImGui::Badge(text.c_str(), (ImGui::ImGuiBadgeVariant)v, rounding, (ImTextureID)0, ImVec2(0, 0), icon);
        }
        return;
    }
    ImVec4 b = pgee::color(bg), f;
    bool has_fg = pgee::opt_color(fg, &f);
    ImGui::Badge(text.c_str(), b, has_fg ? &f : nullptr, rounding, (ImTextureID)0, ImVec2(0, 0), icon);
}

static PyObject* badge(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"text", "bg", "fg", "rounding", "icon", NULL};
    PyObject *text, *bg = nullptr, *fg = Py_None;
    double rounding = -1.0;
    const char* icon = nullptr;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "U|OOdz", (char**)kwlist, &text, &bg, &fg, &rounding, &icon)) return NULL;
    PGEE_TRY pgee::enter(); draw_badge(pgee::str(text), bg, fg, (float)rounding, icon); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* pill(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"text", "bg", "fg", "icon", NULL};
    PyObject *text, *bg = nullptr, *fg = Py_None;
    const char* icon = nullptr;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "U|OOz", (char**)kwlist, &text, &bg, &fg, &icon)) return NULL;
    PGEE_TRY pgee::enter(); draw_badge(pgee::str(text), bg, fg, 999.0f, icon); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* kbd(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"key_label", NULL};
    const char* label;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s", (char**)kwlist, &label)) return NULL;
    PGEE_TRY pgee::enter(); ImGui::Kbd(label); Py_RETURN_NONE; PGEE_CATCH
}

static PyMethodDef badge_methods[] = {
    {"badge", PGEE_KW badge, METH_VARARGS | METH_KEYWORDS,
     "badge(text, bg=BadgeVariant.default, fg=None, rounding=-1.0, icon=None): a small rounded label.\n"
     "bg: a BadgeVariant or a colour; fg: text colour (default: the variant's, or automatic contrast);\n"
     "icon: a vector icon name or a registered memory image drawn at the left."},
    {"pill", PGEE_KW pill, METH_VARARGS | METH_KEYWORDS, "pill(text, bg=BadgeVariant.default, fg=None, icon=None): a fully rounded badge."},
    {"kbd", PGEE_KW kbd, METH_VARARGS | METH_KEYWORDS, "kbd(key_label): a keyboard key cap, e.g. kbd(\"Ctrl+C\")."},
    {"tag", PGEE_KW badge, METH_VARARGS | METH_KEYWORDS, "Alias of badge()."},
    {"key", PGEE_KW kbd, METH_VARARGS | METH_KEYWORDS, "Alias of kbd()."},
    {"key_cap", PGEE_KW kbd, METH_VARARGS | METH_KEYWORDS, "Alias of kbd()."},
    {NULL, NULL, 0, NULL}
};

int pgee_init_badges(PyObject* m) {
    PyObject* enum_mod = PyImport_ImportModule("enum");
    if (!enum_mod) return -1;
    g_BadgeVariant = PyObject_CallMethod(enum_mod, "IntEnum", "s[(si)(si)(si)(si)(si)(si)]", "BadgeVariant",
                                         "default", 0, "primary", 1, "success", 2, "warning", 3, "danger", 4, "info", 5);
    Py_DECREF(enum_mod);
    if (!g_BadgeVariant) return -1;
    PyObject_SetAttrString(g_BadgeVariant, "__module__", PyUnicode_FromString("XPPython3.xp_imgui.imgee.badges"));
    PyErr_Clear();
    Py_INCREF(g_BadgeVariant);
    if (PyModule_AddFunctions(m, badge_methods) < 0 || PyModule_AddObject(m, "BadgeVariant", g_BadgeVariant) < 0
        || PyModule_AddObject(m, "ROUNDING_PILL", PyFloat_FromDouble(999.0)) < 0)
        return -1;
    return 0;
}

// ---- icons ------------------------------------------------------------------------------------------

static PyObject* icon(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"name", "size", "color", NULL};
    const char* name;
    double size = 0.0;
    PyObject* color = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|dO", (char**)kwlist, &name, &size, &color)) return NULL;
    PGEE_TRY
        pgee::enter();
        ImVec4 c;
        bool has = pgee::opt_color(color, &c);
        ImGui::Icon(name, (float)size, has ? &c : nullptr);
        Py_RETURN_NONE;
    PGEE_CATCH
}

static PyObject* icon_button(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"str_id", "icon_name", "size", "tooltip", "icon_color", NULL};
    const char *sid, *name, *tip = nullptr;
    PyObject *size = Py_None, *color = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "ss|OzO", (char**)kwlist, &sid, &name, &size, &tip, &color)) return NULL;
    PGEE_TRY
        pgee::enter();
        ImVec2 sz(0, 0);
        ImVec4 c;
        pgee::opt_vec2(size, &sz);
        bool has = pgee::opt_color(color, &c);
        return PyBool_FromLong(ImGui::IconButton(sid, name, sz, tip, has ? &c : nullptr));
    PGEE_CATCH
}

static PyObject* button_icon(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"label", "icon_name", "size", "icon_on_right", "tooltip", "icon_color", NULL};
    const char *label, *name, *tip = nullptr;
    PyObject *size = Py_None, *color = Py_None;
    int right = 0;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "ss|OpzO", (char**)kwlist, &label, &name, &size, &right, &tip, &color))
        return NULL;
    PGEE_TRY
        pgee::enter();
        ImVec2 sz(0, 0);
        ImVec4 c;
        pgee::opt_vec2(size, &sz);
        bool has = pgee::opt_color(color, &c);
        return PyBool_FromLong(ImGui::ButtonIcon(label, name, sz, right != 0, tip, has ? &c : nullptr));
    PGEE_CATCH
}

static PyObject* draw_vector_icon(PyObject*, PyObject* args) {
    PyObject *dl, *pos;
    double size;
    unsigned long col;
    const char* name;
    if (!PyArg_ParseTuple(args, "OOdks", &dl, &pos, &size, &col, &name)) return NULL;
    PGEE_TRY
        pgee::enter();
        ImDrawList* list = pgee::draw_list_arg(dl);
        return PyBool_FromLong(ImGui::DrawVectorIcon(list, pgee::vec2(pos), (float)size, (ImU32)col, name));
    PGEE_CATCH
}

static PyObject* normalize_icon_name(PyObject*, PyObject* arg) {
    PGEE_TRY
        std::string s = ImGui::NormalizeIconName(pgee::str(arg).c_str());
        return PyUnicode_FromStringAndSize(s.data(), (Py_ssize_t)s.size());
    PGEE_CATCH
}

static PyObject* is_vector_icon(PyObject*, PyObject* arg) {
    PGEE_TRY return PyBool_FromLong(ImGui::IsVectorIcon(pgee::str(arg).c_str())); PGEE_CATCH
}

static PyMethodDef icon_methods[] = {
    {"icon", PGEE_KW icon, METH_VARARGS | METH_KEYWORDS,
     "icon(name, size=0.0, color=None): an inline vector icon, text-height by default, in the text colour."},
    {"icon_button", PGEE_KW icon_button, METH_VARARGS | METH_KEYWORDS,
     "icon_button(str_id, icon_name, size=None, tooltip=None, icon_color=None) -> clicked"},
    {"button_icon", PGEE_KW button_icon, METH_VARARGS | METH_KEYWORDS,
     "button_icon(label, icon_name, size=None, icon_on_right=False, tooltip=None, icon_color=None) -> clicked"},
    {"draw_vector_icon", draw_vector_icon, METH_VARARGS,
     "draw_vector_icon(draw_list, pos, size, col, name) -> bool: draw into the window / foreground /\n"
     "background draw list (or None for the window's) in the square [pos, pos + size]; False for unknown names."},
    {"normalize_icon_name", normalize_icon_name, METH_O, "\"ICON_FA_UNDO\", \":undo:\", \"caret_up\", \"\xe2\x86\xba\" -> \"undo\", \"caret-up\", ..."},
    {"is_vector_icon", is_vector_icon, METH_O, "Is name (after normalization) one of the drawn icons?"},
    {NULL, NULL, 0, NULL}
};

int pgee_init_icons(PyObject* m) { return PyModule_AddFunctions(m, icon_methods); }
