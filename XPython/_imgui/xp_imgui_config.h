// XPPython3's Dear ImGui configuration (IMGUI_USER_CONFIG), for the _imgui extension module.
//
// Every file that includes imgui.h for this module (ImGui itself, the bindings, ImGee) must see the
// same configuration: several of these settings change struct layouts. The Makefile fragment
// (imgui.mk) passes -DIMGUI_USER_CONFIG="xp_imgui_config.h", and also -DIMGUI_BUNDLE_PYTHON_API,
// which imgui.h tests before it includes this file.
#pragma once

#include <stdexcept>
#include <string>

// ImGui's asserts become C++ exceptions, which nanobind turns into Python RuntimeError: a plugin's
// mistake (e.g. an unbalanced Begin/End) raises in Python instead of aborting X-Plane.
#define IM_ASSERT(_EXPR)                                                                              \
    do {                                                                                              \
        if (!(_EXPR))                                                                                 \
            throw std::runtime_error(std::string("IM_ASSERT( " #_EXPR " )   ---   ") + __FILE__ + ":" \
                                     + std::to_string(__LINE__));                                     \
    } while (0)

// As imgui_bundle's Python build, which the vendored generated bindings were produced for.
#define ImTextureID int                   // the bindings pass texture ids as Python ints
#define ImDrawIdx unsigned int            // 32-bit indices: large draw lists (markdown, tables) need them
#define IMGUI_USE_WCHAR32                 // the full Unicode range (symbols, CJK beyond the BMP)
#define IMGUI_DISABLE_OBSOLETE_FUNCTIONS
