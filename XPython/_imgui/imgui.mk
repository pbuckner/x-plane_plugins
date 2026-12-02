# _imgui: XPPython3's Dear ImGui extension module (ImGui compiled in, nanobind bindings).
# Included at the end of XPython/Makefile; run from a platform directory, on that platform:
#
#   make -C mac imgui            # mac/_imgui.cpython-312-darwin.so          (universal: arm64 + x86_64)
#   make -C lin imgui            # lin/_imgui.cpython-312-x86_64-linux-gnu.so
#   make -C win imgui            # win/_imgui.cp312-win_amd64.pyd            (MSYS2 MINGW64 shell)
#   make -C <plat> imgui-install # copy it to Resources/plugins/XPPython3/xp_imgui/ (to test from the repo)
#   make -C <plat> imgui-clean
#
# The release zips pick the three modules up from mac/, lin/ and win/ (see the zip rule in ../Makefile),
# as they do XPPython3.xpl.
#
# Sources: the XPython/imgui, XPython/nanobind and XPython/ImGee submodules, and XPython/_imgui
# (module.cpp, the ImGui configuration, the generated bindings vendored from imgui_bundle in
# _imgui/generated, and ImGee's bindings in _imgui/imgee).
#
# Python symbols are left for the loader: on macOS with -undefined dynamic_lookup, on Linux by
# default (XPPython3 dlopen()s libpython RTLD_GLOBAL), on Windows through python312.dll's import
# library (win/Makefile makes libpython312.dll.a). The C++ runtime is linked statically on Linux and
# Windows, so the module needs nothing installed beyond what XPPython3.xpl itself needs.

IMGUI_MK_DIR  := $(dir $(lastword $(MAKEFILE_LIST)))
IMGUI_ROOT    := $(abspath $(IMGUI_MK_DIR)..)
IMGUI_SRCDIR  := $(IMGUI_ROOT)/imgui
IMGUI_NBDIR   := $(IMGUI_ROOT)/nanobind
IMGUI_BINDDIR := $(IMGUI_ROOT)/_imgui
IMGUI_GEEDIR  := $(IMGUI_ROOT)/ImGee
IMGUI_OBJDIR  := imgui_obj
IMGUI_INSTALL := $(IMGUI_ROOT)/Resources/plugins/XPPython3/xp_imgui

# The module's file name on each platform (also used by the zip rule in ../Makefile)
IMGUI_MODULE_Darwin  := _imgui.cpython-312-darwin.so
IMGUI_MODULE_Linux   := _imgui.cpython-312-x86_64-linux-gnu.so
IMGUI_MODULE_Windows := _imgui.cp312-win_amd64.pyd

# Must match for every file that includes imgui.h (see _imgui/xp_imgui_config.h).
IMGUI_DEFS := -DIMGUI_BUNDLE_PYTHON_API '-DIMGUI_USER_CONFIG="xp_imgui_config.h"' -DNDEBUG

IMGUI_CORE := imgui imgui_draw imgui_widgets imgui_tables imgui_demo imgui_stacklayout
IMGUI_NB   := nb_internals nb_func nb_type nb_enum nb_ndarray nb_static_property common error trampoline implicit
IMGUI_GEN  := pybind_imgui pybind_imgui_internal imgui_pywrappers imgui_internal_pywrappers
# ImGee's bindings (_imgui/imgee/*.cpp), and ImGee's one source file (its stb_image decoder)
IMGUI_GEE  := binding casts mod_themes mod_badges_icons mod_widgets mod_tooltip mod_markdown \
              mod_typography mod_viewer mod_demo
IMGUI_GEE_HDRS := $(wildcard $(IMGUI_BINDDIR)/imgee/*.h)
# IMGEE_EXTERNAL_STB_IMAGE: stb_image is compiled once, in imgee_stb_image.cpp.
# IMGEE_NO_IMGWINDOW_BRIDGE: not an ImgWindow host. ImGee headers are third-party: no warnings.
IMGUI_GEE_FLAGS := -I$(IMGUI_GEEDIR) -I$(IMGUI_BINDDIR)/imgee -DIMGEE_EXTERNAL_STB_IMAGE -DIMGEE_NO_IMGWINDOW_BRIDGE -w

# Per platform:
#   IMGUI_ARCHS     one object directory (and link) per entry; only macOS has more than one
#   IMGUI_TARGET    compiler flag selecting the architecture $(1) (macOS only)
#   IMGUI_PYINC     Python 3.12 headers
#   IMGUI_PLATFLAGS extra compile flags
#   IMGUI_LINK      link command for architecture $(1); objects follow
#   IMGUI_LIBS      libraries, after the objects
#   IMGUI_LINKDEPS  extra prerequisites of the link
ifeq ($(TARGET), Darwin)
IMGUI_ARCHS     := arm64 x86_64
IMGUI_TARGET     = -target $(1)-apple-macos12
IMGUI_PYINC     := -I/Library/Frameworks/Python.framework/Versions/3.12/include/python3.12
IMGUI_PLATFLAGS :=
IMGUI_LINK       = $(CXX) $(call IMGUI_TARGET,$(1)) -bundle -undefined dynamic_lookup -Wl,-dead_strip
IMGUI_LIBS      :=
IMGUI_LINKDEPS  :=
endif

ifeq ($(TARGET), Linux)
IMGUI_ARCHS     := x86_64
IMGUI_TARGET     =
IMGUI_PYINC     := $(shell python3.12-config --includes)
IMGUI_PLATFLAGS := -ffunction-sections -fdata-sections
# Static libstdc++/libgcc, kept private (--exclude-libs), so the module runs on Linux systems older
# than the build machine and cannot clash with another plugin's C++ runtime. No libpython: its
# symbols are already global in X-Plane's process.
IMGUI_LINK       = $(CXX) -shared -Wl,--gc-sections -Wl,--exclude-libs,ALL -static-libstdc++ -static-libgcc
IMGUI_LIBS      :=
IMGUI_LINKDEPS  :=
endif

ifeq ($(TARGET), Windows)
IMGUI_ARCHS     := x86_64
IMGUI_TARGET     =
# PYDEV312 comes from win/Makefile (python.org's 3.12, whose pyconfig.h supports MinGW-w64)
IMGUI_PYINC     := -I$(PYDEV312)/include
# -mbig-obj: the generated bindings have more sections than a plain COFF object allows
IMGUI_PLATFLAGS := -ffunction-sections -fdata-sections -Wa,-mbig-obj
# As XPPython3.xpl: static libgcc / libstdc++ / winpthread, so no MinGW DLLs are needed. Only
# PyInit__imgui is exported (nanobind marks it dllexport, which turns off MinGW's export-all).
IMGUI_LINK       = $(CXX) -shared -Wl,--gc-sections -static-libgcc -static-libstdc++ -static
IMGUI_LIBS      := -L. -lpython312.dll
IMGUI_LINKDEPS  := libpython312.dll.a
endif

IMGUI_MODULE := $(IMGUI_MODULE_$(TARGET))

IMGUI_CXXFLAGS := -std=c++17 -fPIC -fvisibility=hidden -fvisibility-inlines-hidden -fno-strict-aliasing \
                  $(IMGUI_PLATFLAGS) $(IMGUI_DEFS) -I$(IMGUI_BINDDIR) -I$(IMGUI_BINDDIR)/generated \
                  -I$(IMGUI_SRCDIR) -I$(IMGUI_NBDIR)/include -I$(IMGUI_NBDIR)/ext/robin_map/include $(IMGUI_PYINC)
# ImGui itself for speed; the bindings and nanobind for size (nanobind's recommendation)
IMGUI_OPT      := -O2
IMGUI_OPT_BIND := -Os

.PHONY: imgui imgui-install imgui-clean

ifneq ($(IMGUI_MODULE),)
imgui: $(IMGUI_MODULE)

# per architecture: compile everything into imgui_obj/<arch>/, link one module per arch
define IMGUI_ARCH_RULES
$(IMGUI_OBJDIR)/$(1)/core_%.o: $(IMGUI_SRCDIR)/%.cpp $(IMGUI_BINDDIR)/xp_imgui_config.h
	@mkdir -p $$(@D)
	$(CXX) $(call IMGUI_TARGET,$(1)) $(IMGUI_CXXFLAGS) $(IMGUI_OPT) -w -c $$< -o $$@
$(IMGUI_OBJDIR)/$(1)/core_imgui_stdlib.o: $(IMGUI_SRCDIR)/misc/cpp/imgui_stdlib.cpp $(IMGUI_BINDDIR)/xp_imgui_config.h
	@mkdir -p $$(@D)
	$(CXX) $(call IMGUI_TARGET,$(1)) $(IMGUI_CXXFLAGS) $(IMGUI_OPT) -w -c $$< -o $$@
$(IMGUI_OBJDIR)/$(1)/nb_%.o: $(IMGUI_NBDIR)/src/%.cpp
	@mkdir -p $$(@D)
	$(CXX) $(call IMGUI_TARGET,$(1)) $(IMGUI_CXXFLAGS) $(IMGUI_OPT_BIND) -DNB_COMPACT_ASSERTIONS -w -c $$< -o $$@
$(IMGUI_OBJDIR)/$(1)/gen_%.o: $(IMGUI_BINDDIR)/generated/%.cpp $(IMGUI_BINDDIR)/xp_imgui_config.h
	@mkdir -p $$(@D)
	$(CXX) $(call IMGUI_TARGET,$(1)) $(IMGUI_CXXFLAGS) $(IMGUI_OPT_BIND) -w -c $$< -o $$@
$(IMGUI_OBJDIR)/$(1)/module.o: $(IMGUI_BINDDIR)/module.cpp $(IMGUI_BINDDIR)/xp_imgui_config.h
	@mkdir -p $$(@D)
	$(CXX) $(call IMGUI_TARGET,$(1)) $(IMGUI_CXXFLAGS) $(IMGUI_OPT_BIND) -Wall -Wextra -c $$< -o $$@
$(IMGUI_OBJDIR)/$(1)/gee_%.o: $(IMGUI_BINDDIR)/imgee/%.cpp $(IMGUI_GEE_HDRS) $(IMGUI_BINDDIR)/xp_imgui_config.h
	@mkdir -p $$(@D)
	$(CXX) $(call IMGUI_TARGET,$(1)) $(IMGUI_CXXFLAGS) $(IMGUI_GEE_FLAGS) $(IMGUI_OPT) -c $$< -o $$@
$(IMGUI_OBJDIR)/$(1)/gee_imgee_stb_image.o: $(IMGUI_GEEDIR)/imgee_stb_image.cpp
	@mkdir -p $$(@D)
	$(CXX) $(call IMGUI_TARGET,$(1)) $(IMGUI_CXXFLAGS) $(IMGUI_GEE_FLAGS) $(IMGUI_OPT) -c $$< -o $$@

$(IMGUI_OBJDIR)/$(1)/$(IMGUI_MODULE): $(IMGUI_OBJDIR)/$(1)/module.o \
		$(patsubst %,$(IMGUI_OBJDIR)/$(1)/core_%.o,$(IMGUI_CORE) imgui_stdlib) \
		$(patsubst %,$(IMGUI_OBJDIR)/$(1)/nb_%.o,$(IMGUI_NB)) \
		$(patsubst %,$(IMGUI_OBJDIR)/$(1)/gen_%.o,$(IMGUI_GEN)) \
		$(patsubst %,$(IMGUI_OBJDIR)/$(1)/gee_%.o,$(IMGUI_GEE) imgee_stb_image) \
		$(IMGUI_LINKDEPS)
	$(call IMGUI_LINK,$(1)) -o $$@ $$(filter %.o,$$^) $(IMGUI_LIBS)
endef
$(foreach a,$(IMGUI_ARCHS),$(eval $(call IMGUI_ARCH_RULES,$(a))))

ifeq ($(TARGET), Darwin)
$(IMGUI_MODULE): $(foreach a,$(IMGUI_ARCHS),$(IMGUI_OBJDIR)/$(a)/$(IMGUI_MODULE))
	lipo -create -output $@ $^
	strip -x $@
	codesign --force -s - $@
	@file $@
else
$(IMGUI_MODULE): $(IMGUI_OBJDIR)/$(IMGUI_ARCHS)/$(IMGUI_MODULE)
	cp $< $@
	strip --strip-unneeded $@
	@file $@
endif

# rm first: on macOS, overwriting a loaded or cached signed binary in place (same inode) gets the next
# process that loads it killed (SIGKILL, code signature mismatch). A new file avoids that.
imgui-install: $(IMGUI_MODULE)
	rm -f $(IMGUI_INSTALL)/$(IMGUI_MODULE)
	cp $(IMGUI_MODULE) $(IMGUI_INSTALL)/

else
imgui imgui-install:
	@echo "_imgui: unknown TARGET=$(TARGET) (expected Darwin, Linux or Windows)"; exit 1
endif

imgui-clean:
	rm -rf ./$(IMGUI_OBJDIR)
	rm -f ./_imgui.*.so ./_imgui.*.pyd
