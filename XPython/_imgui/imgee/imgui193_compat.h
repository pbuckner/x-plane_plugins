// ImGui 1.93.0 renamed ImDrawFlags_RoundCornersXXX -> ImDrawFlags_RoundXXX. The old names exist only
// without IMGUI_DISABLE_OBSOLETE_FUNCTIONS, which xp_imgui_config.h defines; ImGee (1.84 .. 1.92) still uses
// them. These are enum values, not layout. (Upstream ImGee could test IMGUI_VERSION_NUM >= 19300.)
#pragma once
#include "imgui.h"
#if IMGUI_VERSION_NUM >= 19300 && defined(IMGUI_DISABLE_OBSOLETE_FUNCTIONS)
#define ImDrawFlags_RoundCornersTopLeft     ImDrawFlags_RoundTopLeft
#define ImDrawFlags_RoundCornersTopRight    ImDrawFlags_RoundTopRight
#define ImDrawFlags_RoundCornersBottomLeft  ImDrawFlags_RoundBottomLeft
#define ImDrawFlags_RoundCornersBottomRight ImDrawFlags_RoundBottomRight
#define ImDrawFlags_RoundCornersNone        ImDrawFlags_RoundNone
#define ImDrawFlags_RoundCornersAll         ImDrawFlags_RoundAll
#define ImDrawFlags_RoundCornersTop         ImDrawFlags_RoundTop
#define ImDrawFlags_RoundCornersBottom      ImDrawFlags_RoundBottom
#define ImDrawFlags_RoundCornersLeft        ImDrawFlags_RoundLeft
#define ImDrawFlags_RoundCornersRight       ImDrawFlags_RoundRight
#endif
