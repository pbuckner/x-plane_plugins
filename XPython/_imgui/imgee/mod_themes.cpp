// _imgui.imgee.themes: ImGee's curated colour themes (themes/imgui_styles.h) plus Dear ImGui's own.
#include "common.h"

// The style argument exists for compatibility with imgee/pygee; only the current style is supported.
static bool current_style_only(PyObject* style) {
    if (!style || style == Py_None) return true;
    PyErr_SetString(PyExc_NotImplementedError, "imgee themes apply to the current ImGui style only (pass no style)");
    return false;
}

#define THEME_FN(pyname, call)                                                                     \
    static PyObject* pyname(PyObject*, PyObject* args, PyObject* kw) {                             \
        static const char* kwlist[] = {"style", NULL};                                             \
        PyObject* style = Py_None;                                                                 \
        if (!PyArg_ParseTupleAndKeywords(args, kw, "|O", (char**)kwlist, &style)) return NULL;     \
        if (!current_style_only(style)) return NULL;                                               \
        PGEE_TRY pgee::enter(); call; Py_RETURN_NONE; PGEE_CATCH                                   \
    }
THEME_FN(style_colors_charcoal, ImGui::StyleColorsCharcoal())
THEME_FN(style_colors_rusty, ImGui::StyleColorsRusty())
THEME_FN(style_colors_paper_light, ImGui::StyleColorsPaperLight())
THEME_FN(apply_default_theme, ImGui::ApplyDefaultTheme())

static const char* THEME_NAMES[] = {"Charcoal (Default)", "Rusty (Aviation)", "ImGui Dark", "ImGui Classic", "ImGui Light",
                                    "Paper Light"};
static const char* THEME_TIPS[] = {
    "**Charcoal (Default)**\nSleek modern slate/graphite flight deck palette.",
    "**Rusty (Aviation)**\nWarm aviation bronze & terracotta palette (ABC classic).",
    "**ImGui Dark**\nStock Dear ImGui dark gray color scheme.",
    "**ImGui Classic**\nLegacy Dear ImGui purplish-blue color scheme.",
    "**ImGui Light**\nHigh-contrast light daytime color scheme.",
    "**Paper Light**\nImGee's warm, low-glare paper palette for daytime reading.",
};
static const int N_THEMES = 6;

static PyObject* apply_theme(PyObject*, PyObject* arg) {
    long idx = PyLong_AsLong(arg);
    if (idx == -1 && PyErr_Occurred()) return NULL;
    if (idx < 0) idx += N_THEMES;
    if (idx < 0 || idx >= N_THEMES) { PyErr_SetString(PyExc_IndexError, "theme index out of range"); return NULL; }
    PGEE_TRY
        pgee::enter();
        switch (idx) {
            case 0: ImGui::StyleColorsCharcoal(); break;
            case 1: ImGui::StyleColorsRusty(); break;
            case 2: ImGui::StyleColorsDark(); break;
            case 3: ImGui::StyleColorsClassic(); break;
            case 4: ImGui::StyleColorsLight(); break;
            default: ImGui::StyleColorsPaperLight(); break;
        }
        Py_RETURN_NONE;
    PGEE_CATCH
}

static PyMethodDef methods[] = {
    {"style_colors_charcoal", PGEE_KW style_colors_charcoal, METH_VARARGS | METH_KEYWORDS, "ImGui::StyleColorsCharcoal: modern slate / graphite."},
    {"style_colors_rusty", PGEE_KW style_colors_rusty, METH_VARARGS | METH_KEYWORDS, "ImGui::StyleColorsRusty: warm aviation bronze / terracotta."},
    {"style_colors_paper_light", PGEE_KW style_colors_paper_light, METH_VARARGS | METH_KEYWORDS, "ImGui::StyleColorsPaperLight: warm low-glare light theme."},
    {"apply_default_theme", PGEE_KW apply_default_theme, METH_VARARGS | METH_KEYWORDS, "ImGui::ApplyDefaultTheme (Charcoal)."},
    {"apply_theme", apply_theme, METH_O, "apply_theme(idx): apply THEME_NAMES[idx] to the current ImGui context."},
    {NULL, NULL, 0, NULL}
};

int pgee_init_themes(PyObject* m) {
    PyObject* names = PyList_New(N_THEMES);
    PyObject* tips = PyList_New(N_THEMES);
    if (!names || !tips) return -1;
    for (int i = 0; i < N_THEMES; i++) {
        PyList_SET_ITEM(names, i, PyUnicode_FromString(THEME_NAMES[i]));
        PyList_SET_ITEM(tips, i, PyUnicode_FromString(THEME_TIPS[i]));
    }
    if (PyModule_AddFunctions(m, methods) < 0 || PyModule_AddObject(m, "THEME_NAMES", names) < 0
        || PyModule_AddObject(m, "THEME_TIPS", tips) < 0)
        return -1;
    return 0;
}
