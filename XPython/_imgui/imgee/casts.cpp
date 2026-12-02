// _imgui.imgee: the C++ objects behind the imgui module's Python objects. imgee's bindings are plain
// C-API; these three conversions go through nanobind, which made the Python objects (the generated
// bindings in ../generated) and knows the pointer each one wraps.
#include <nanobind/nanobind.h>

#include "common.h"

namespace nb = nanobind;

template <class T> static T* cast_ptr(PyObject* o, const char* what) {
    try {
        return nb::cast<T*>(nb::handle(o));
    } catch (const nb::cast_error&) {
        PyErr_Format(PyExc_TypeError, "expected an imgui %s, not %.100s", what, Py_TYPE(o)->tp_name);
        throw pgee::PyError();
    }
}

ImGuiContext* pgee::context_arg(PyObject* ctx) {
    if (!ctx || ctx == Py_None) return ImGui::GetCurrentContext();
    return cast_ptr<ImGuiContext>(ctx, "Context");
}

ImFont* pgee::font_arg(PyObject* font) {
    if (!font || font == Py_None) return nullptr;
    return cast_ptr<ImFont>(font, "ImFont");
}

ImDrawList* pgee::draw_list_arg(PyObject* dl) {
    if (!dl || dl == Py_None) return ImGui::GetWindowDrawList();
    return cast_ptr<ImDrawList>(dl, "ImDrawList");
}
