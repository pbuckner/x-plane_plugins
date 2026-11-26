# Vendored from imgui_bundle

These files are copied, unmodified, from [imgui_bundle](https://github.com/pthom/imgui_bundle)
v1.93.0 (commit bfdaac0cb8431ab5239ba3dc38ff71f8b55f9c41), MIT licence (see LICENSE-imgui_bundle):

| file | from | what |
|---|---|---|
| pybind_imgui.cpp | external/imgui/bindings/ | litgen-generated nanobind bindings for imgui.h |
| pybind_imgui_internal.cpp | external/imgui/bindings/ | litgen-generated nanobind bindings for imgui_internal.h |
| imgui_pywrappers.{h,cpp} | external/imgui/imgui_pywrappers/ | hand-written helpers the bindings call |
| imgui_internal_pywrappers.{h,cpp} | external/imgui/imgui_pywrappers/ | the same, for imgui_internal.h |

They match ImGui at pthom/imgui ce5a44c (the XPython/imgui submodule). When the ImGui submodule
moves, regenerate them with litgen (imgui_bundle's external/imgui/bindings/generate_imgui.py and
litgen_options_imgui.py) or copy them from the matching imgui_bundle release.

The type stubs `Resources/plugins/XPPython3/xp_imgui/imgui.pyi` and `imgui_internal.pyi` come from
the same imgui_bundle release (`bindings/imgui_bundle/imgui/__init__.pyi` and `internal.pyi`). After
updating these files, regenerate the stubs from that release's checkout:

    python3 XPython/_imgui/make_stubs.py <imgui_bundle checkout>
