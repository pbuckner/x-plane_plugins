// _imgui.imgee.typography: ImGee's semantic font roles (extensions/Typography/imgui_font_roles.h) and
// StyledText (imgui_styled_text.h). Roles are kept per window (ImGui context), since each window
// has its own font atlas; set them from that window's draw callback.
#include "common.h"

static ImGui::ImFontRole role_arg(PyObject* o) {
    long r = PyLong_AsLong(o);
    if (r == -1 && PyErr_Occurred()) throw pgee::PyError();
    if (r < 0 || r >= (long)ImGui::ImFontRole::Count) { PyErr_SetString(PyExc_ValueError, "unknown font role"); throw pgee::PyError(); }
    return (ImGui::ImFontRole)r;
}

static PyObject* set_font_role(PyObject*, PyObject* args) {
    PyObject *role, *font;
    if (!PyArg_ParseTuple(args, "OO", &role, &font)) return NULL;
    PGEE_TRY pgee::enter(); ImGui::SetFontRole(role_arg(role), pgee::font_arg(font)); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* clear_font_roles(PyObject*, PyObject*) {
    PGEE_TRY pgee::enter(); ImGui::ClearFontRoles(); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* push_font_role(PyObject*, PyObject* role) {
    PGEE_TRY pgee::enter(); ImGui::PushFontRole(role_arg(role)); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* pop_font_role(PyObject*, PyObject*) {
    PGEE_TRY pgee::enter(); ImGui::PopFontRole(); Py_RETURN_NONE; PGEE_CATCH
}

#define TEXT_FN(pyname, cxx)                                                                         \
    static PyObject* pyname(PyObject*, PyObject* arg) {                                              \
        PGEE_TRY pgee::enter(); std::string s = pgee::str(arg); ImGui::cxx(s.data(), s.data() + s.size()); Py_RETURN_NONE; PGEE_CATCH \
    }
TEXT_FN(title_text, TitleTextUnformatted)
TEXT_FN(small_text, SmallTextUnformatted)
TEXT_FN(tiny_text, TinyTextUnformatted)
TEXT_FN(mono_text, MonoTextUnformatted)
TEXT_FN(bold_italic_text, BoldItalicTextUnformatted)
TEXT_FN(styled_text, StyledTextUnformatted)
TEXT_FN(styled_text_wrapped, StyledTextWrappedUnformatted)

static PyMethodDef methods[] = {
    {"set_font_role", set_font_role, METH_VARARGS, "set_font_role(role, font): assign an ImFont (or None) to a FontRole for this window."},
    {"clear_font_roles", clear_font_roles, METH_NOARGS, "Unassign every role for this window."},
    {"push_font_role", push_font_role, METH_O, "push_font_role(role): like imgui.push_font with the role's font (pair with pop_font_role)."},
    {"pop_font_role", pop_font_role, METH_NOARGS, NULL},
    {"title_text", title_text, METH_O, "title_text(text): in the Title role's font."},
    {"small_text", small_text, METH_O, "small_text(text): in the Small role's font."},
    {"tiny_text", tiny_text, METH_O, "tiny_text(text): in the Tiny role's font (else Small)."},
    {"mono_text", mono_text, METH_O, "mono_text(text): in the Monospace role's font."},
    {"bold_italic_text", bold_italic_text, METH_O, "bold_italic_text(text): in the BoldItalic role's font."},
    {"styled_text", styled_text, METH_O, "styled_text(markup): baseline-aligned inline rich text (ImGee StyledText markup)."},
    {"styled_text_wrapped", styled_text_wrapped, METH_O, "styled_text_wrapped(markup): StyledText, wrapped at the window edge."},
    {NULL, NULL, 0, NULL}
};

int pgee_init_typography(PyObject* m) {
    PyObject* enum_mod = PyImport_ImportModule("enum");
    PyObject* roles = enum_mod ? PyObject_CallMethod(enum_mod, "IntEnum", "s[(si)(si)(si)(si)(si)(si)(si)(si)(si)(si)(si)(si)(si)]",
        "FontRole", "regular", 0, "title", 1, "small", 2, "bold", 3, "bold_large", 4, "monospace", 5, "italic", 6,
        "monospace_medium", 7, "bold_italic", 8, "heading1", 9, "heading2", 10, "heading3", 11, "tiny", 12) : nullptr;
    Py_XDECREF(enum_mod);
    if (!roles) return -1;
    if (PyModule_AddFunctions(m, methods) < 0 || PyModule_AddObject(m, "FontRole", roles) < 0) return -1;
    return 0;
}
