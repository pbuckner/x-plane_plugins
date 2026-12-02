// _imgui.imgee: ImGee (https://github.com/slgoldberg/ImGee, the XPython/ImGee submodule, unmodified)
// for Python, compiled into XPPython3's _imgui module next to the ImGui it draws with. Shared
// declarations for the binding files (a thin Python C-API layer, one mod_*.cpp per submodule).
#pragma once
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <structmember.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>

#include "imgui.h"
#include "imgui_internal.h"
#include "imgui193_compat.h"

// ImGee reaches outside the process in three ways, all redirected here (see binding.cpp):
//   * links: OpenURL() runs system("open \"<url>\" &") / ("xdg-open ...") on macOS / Linux, and
//     ShellExecuteA (looked up with GetProcAddress) on Windows. A quote in a URL from Markdown
//     content would run shell commands, and any link could launch a program. Here links go to
//     pgee::open_url(): web pages open in the browser (Python's webbrowser), local documents only
//     if they are a document type, and nothing else.
//   * remote images: popen("curl ... '<url>'") on macOS / Linux, WinINet on Windows: refused.
int   pgee_safe_system(const char* command);
FILE* pgee_no_popen(const char* command, const char* mode);
#if defined(_WIN32)
// windows.h first, as ImGee includes it, so the GetProcAddress macro below does not rename its
// declaration -- only ImGee's calls.
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
FARPROC WINAPI pgee_GetProcAddress(HMODULE module, LPCSTR name);
#define GetProcAddress pgee_GetProcAddress
#endif
#define system pgee_safe_system
#define popen  pgee_no_popen
#include "imgee.h"
#ifdef IMGEE_BINDING_DEMO               // mod_demo.cpp: ImGee's showcase window, under the same rules
#include "imgee_demo.h"
#endif
#undef system
#undef popen
#if defined(_WIN32)
#undef GetProcAddress
#endif

// ---- Python glue ---------------------------------------------------------------------------

// Run C++ that may throw (IM_ASSERT throws std::runtime_error, see xp_imgui_config.h) as a Python call.
#define PGEE_TRY try {
#define PGEE_CATCH } catch (const pgee::PyError&) { return NULL; } \
    catch (const std::exception& e) { PyErr_SetString(PyExc_RuntimeError, e.what()); return NULL; } \
    catch (...) { PyErr_SetString(PyExc_RuntimeError, "unknown C++ exception"); return NULL; }

#define PGEE_KW (PyCFunction)(void (*)(void))

namespace pgee {
    struct PyError {};                                  // a Python exception is already set

    // Called on entry to every binding: notices ImGui context switches (each xp_imgui window has
    // its own context and font atlas), swaps in that context's ImGee font roles, and on a
    // context's first use registers the shutdown hook that drops its ImGee state.
    void enter();

    // conversions (throw PyError with an exception set)
    ImVec2   vec2(PyObject* o);                               // ImVec2, (x, y)
    bool     opt_vec2(PyObject* o, ImVec2* out);              // None -> false
    ImVec4   color(PyObject* o);                              // ImVec4, (r, g, b[, a]), ImU32 int
    bool     opt_color(PyObject* o, ImVec4* out);
    ImGuiID  id(PyObject* o);                                 // int, or str hashed with GetID()
    std::string str(PyObject* o);                             // str -> UTF-8
    std::vector<std::string> strings(PyObject* seq);         // sequence of str
    PyObject* new_vec2(const ImVec2& v);                      // imgui.ImVec2 (new reference)
    PyObject* new_vec4(const ImVec4& v);
    PyObject* changed_float(bool changed, float v);           // (changed, v)
    PyObject* changed_int(bool changed, int v);
    PyObject* changed_bool(bool changed, bool v);

    // The C++ objects behind the imgui module's Python objects (casts.cpp, through nanobind)
    ImGuiContext* context_arg(PyObject* ctx);                 // None -> current context
    ImFont*       font_arg(PyObject* font);                   // None -> nullptr
    ImDrawList*   draw_list_arg(PyObject* dl);                // None -> the window draw list

    // Python callables called from inside ImGui code: errors are logged, never raised through C++.
    void report_callback_error(const char* where);
    void log(const char* msg);
    bool open_url(const std::string& url);                    // see the redirections above

    // per-context state of the binding layer, dropped when the context is destroyed
    void forget_context_images(ImGuiContext* ctx);            // mod_markdown.cpp
    void forget_context_tooltips(ImGuiContext* ctx);          // mod_tooltip.cpp
    void forget_context_demo(ImGuiContext* ctx);              // mod_demo.cpp

    PyObject* imgui_module();                                 // XPPython3's imgui (borrowed)
}

// submodule initialisers, each fills the module it is given
int pgee_init_themes(PyObject* m);
int pgee_init_badges(PyObject* m);
int pgee_init_icons(PyObject* m);
int pgee_init_widgets(PyObject* m);
int pgee_init_tooltip(PyObject* m);
int pgee_init_markdown(PyObject* m);
int pgee_init_typography(PyObject* m);
int pgee_init_viewer(PyObject* m);
int pgee_init_demo(PyObject* m);

// The _imgui.imgee module (binding.cpp), called from _imgui's module init with its imgui submodule.
PyObject* pgee_create_module(PyObject* imgui_module);
