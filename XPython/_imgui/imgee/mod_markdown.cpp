// _imgui.imgee.markdown: ImGee's Markdown renderer (extensions/Markdown) -- CommonMark, sortable and
// resizable GFM tables, GFM callouts, code blocks, inline tags (<badge>, <pill>, <kbd>, <icon>, ...),
// custom tags -- plus memory images for ![alt](name), <icon name> and icon= on badges/pills.
//
// Images: xp_imgui's renderers service ImGui's managed textures, giving each its id when it
// uploads it (the next frame). Each window (ImGui context) gets its own copy of a registered image,
// as each has its own renderer; until the upload, the image is skipped rather than drawn white.
#include "common.h"

#include <map>
#include <memory>

// ---- registered images ----------------------------------------------------------------------------

struct Pixels { int w = 0, h = 0; std::vector<unsigned char> rgba; };
static std::map<std::string, std::shared_ptr<Pixels>> g_images;                       // name -> pixels
static std::map<ImGuiContext*, std::map<std::string, ImTextureData*>> g_textures;     // per window

static ImTextureData* texture_for(const std::string& name) {
    auto img = g_images.find(name);
    if (img == g_images.end()) return nullptr;
    auto& per = g_textures[ImGui::GetCurrentContext()];
    auto it = per.find(name);
    if (it != per.end()) return it->second;
    ImTextureData* t = IM_NEW(ImTextureData)();
    t->Create(ImTextureFormat_RGBA32, img->second->w, img->second->h);
    memcpy(t->Pixels, img->second->rgba.data(), img->second->rgba.size());
    ImGui::RegisterUserTexture(t);                       // the renderer uploads every managed texture
    per[name] = t;
    return t;
}

void pgee::forget_context_images(ImGuiContext* ctx) {
    auto it = g_textures.find(ctx);
    if (it == g_textures.end()) return;
    ImGuiContext* prev = ImGui::GetCurrentContext();
    ImGui::SetCurrentContext(ctx);                       // (the renderer has already released the GPU side)
    for (auto& kv : it->second) {
        ImGui::UnregisterUserTexture(kv.second);
        kv.second->DestroyPixels();
        IM_DELETE(kv.second);
    }
    ImGui::SetCurrentContext(prev);
    g_textures.erase(it);
}

// ImGee's named-texture hook (badge/pill icon=, <icon name>): asked at draw time, every frame.
static ImTextureID resolve_named(const char* name, ImVec2* out_size) {
    ImTextureData* t = name ? texture_for(name) : nullptr;
    if (!t) return (ImTextureID)0;
    if (out_size) *out_size = ImVec2((float)t->Width, (float)t->Height);
    return t->GetTexID();                                // 0 until uploaded: ImGee then draws nothing
}

// The value of a name="..." / name=... attribute in an <img> attribute string, or "".
static std::string name_attribute(const std::string& s) {
    for (size_t p = s.find("name="); p != std::string::npos; p = s.find("name=", p + 5)) {
        if (p > 0 && s[p - 1] != ' ' && s[p - 1] != '\t') continue;      // (not e.g. "filename=")
        size_t v = p + 5;
        if (v < s.size() && (s[v] == '"' || s[v] == '\'')) {
            size_t e = s.find(s[v], v + 1);
            return s.substr(v + 1, (e == std::string::npos ? s.size() : e) - v - 1);
        }
        size_t e = s.find_first_of(" \t/", v);
        return s.substr(v, (e == std::string::npos ? s.size() : e) - v);
    }
    return std::string();
}

// Markdown images: registered memory images only (no disk or network access). The link is whatever the
// Markdown gave: a plain name (![alt](name)), "<name =48 left>", "name{width=220 float=right}", or, for an
// <img ...> tag, the tag's whole attribute string (src="name" width="32" float="left" lightbox /). As
// ImGee's own callback (MarkdownImageService::DefaultMarkdownImageCallback) does, parse it with ImGee's
// modifier parser and apply the modifiers -- size, float, caption, lightbox -- to the result; only the
// texture lookup differs. `name=` is accepted as a synonym of `src=` (LuiGee's <img name=... />).
static ImGui::MarkdownImageData image_callback(ImGui::MarkdownLinkCallbackData data) {
    namespace MIS = ImGui::MarkdownImageService;
    ImGui::MarkdownImageData img;
    std::string raw(data.link ? data.link : "", data.link ? (size_t)data.linkLength : 0);
    MIS::MarkdownImageModifiers mods = MIS::ParseMarkdownImageModifiers(raw);
    std::string name = mods.clean_url;
    if (name.empty()) name = name_attribute(raw);
    if (name.rfind("texture://", 0) == 0) name = name.substr(10);
    ImTextureData* t = texture_for(name);
    if (!t) t = texture_for(raw.substr(0, raw.find('|')));          // "name|modifiers": the name part
    if (t && t->GetTexID() != (ImTextureID)0) {
        ImVec2 native((float)t->Width, (float)t->Height);
        img.isValid = true;
        img.useLinkCallback = false;
        img.user_texture_id = t->GetTexID();
        img.size = img.native_size = native;
        MIS::ApplyMarkdownImageModifiers(img, mods, native, false);
    } else if (t) {
        img.isLoading = true;                            // registered: uploaded by the renderer at the end of this frame
    }
    return img;
}

static PyObject* register_memory_image(PyObject*, PyObject* args) {
    const char* name;
    Py_buffer buf;
    if (!PyArg_ParseTuple(args, "sy*", &name, &buf)) return NULL;
    int w = 0, h = 0;
    unsigned char* px = ImGeeStbi::LoadFromMemory(buf.buf, (size_t)buf.len, &w, &h);
    PyBuffer_Release(&buf);
    if (!px) return Py_BuildValue("(Oii)", Py_False, 0, 0);
    auto p = std::make_shared<Pixels>();
    p->w = w;
    p->h = h;
    p->rgba.assign(px, px + (size_t)w * h * 4);
    ImGeeStbi::ImageFree(px);
    g_images[name] = p;
    return Py_BuildValue("(Oii)", Py_True, w, h);
}

static PyObject* unregister_memory_image(PyObject*, PyObject* arg) {
    PGEE_TRY g_images.erase(pgee::str(arg)); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* has_memory_image(PyObject*, PyObject* arg) {
    PGEE_TRY return PyBool_FromLong(g_images.count(pgee::str(arg)) > 0); PGEE_CATCH
}

static PyObject* image(PyObject*, PyObject* args, PyObject* kw) {
    static const char* kwlist[] = {"name", "size", NULL};
    const char* name;
    PyObject* size = Py_None;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "s|O", (char**)kwlist, &name, &size)) return NULL;
    PGEE_TRY
        pgee::enter();
        ImTextureData* t = texture_for(name);
        if (!t) Py_RETURN_FALSE;
        ImVec2 sz((float)t->Width, (float)t->Height);
        pgee::opt_vec2(size, &sz);
        ImGui::Image(t->GetTexRef(), sz);
        Py_RETURN_TRUE;
    PGEE_CATCH
}

// ---- rendering ---------------------------------------------------------------------------------------

static PyObject* text(PyObject*, PyObject* arg) {
    PGEE_TRY pgee::enter(); ImGui::TextMD(pgee::str(arg)); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* text_wrapped(PyObject*, PyObject* arg) {
    PGEE_TRY pgee::enter(); ImGui::TextWrappedMD(pgee::str(arg)); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* text_link(PyObject*, PyObject* arg) {
    PGEE_TRY pgee::enter(); return PyBool_FromLong((bool)ImGui::Markdown::TextLink(pgee::str(arg))); PGEE_CATCH
}

// ---- custom tags -------------------------------------------------------------------------------------

static std::map<std::string, PyObject*> g_tag_handlers;     // name -> handler(text, param)

static PyObject* register_tag(PyObject*, PyObject* args) {
    const char* name;
    PyObject* handler;
    if (!PyArg_ParseTuple(args, "sO", &name, &handler)) return NULL;
    if (!PyCallable_Check(handler)) { PyErr_SetString(PyExc_TypeError, "handler must be callable"); return NULL; }
    PGEE_TRY
        std::string key(name);
        auto old = g_tag_handlers.find(key);
        Py_INCREF(handler);
        if (old != g_tag_handlers.end()) Py_DECREF(old->second);
        g_tag_handlers[key] = handler;
        ImGui::RegisterMarkdownTag(key, [key](const std::string& text, const std::string& param) {
            auto it = g_tag_handlers.find(key);
            if (it == g_tag_handlers.end()) return;
            PyObject* r = PyObject_CallFunction(it->second, "s#s#", text.data(), (Py_ssize_t)text.size(),
                                                param.data(), (Py_ssize_t)param.size());
            if (r) Py_DECREF(r); else pgee::report_callback_error("markdown tag");
        });
        Py_RETURN_NONE;
    PGEE_CATCH
}

static PyObject* register_style_tag(PyObject*, PyObject* args) {
    const char *name, *params;
    if (!PyArg_ParseTuple(args, "ss", &name, &params)) return NULL;
    PGEE_TRY ImGui::RegisterMarkdownStyleTag(name, params); Py_RETURN_NONE; PGEE_CATCH
}

static PyObject* register_tag_alias(PyObject*, PyObject* args) {
    const char *name, *tmpl;
    if (!PyArg_ParseTuple(args, "ss", &name, &tmpl)) return NULL;
    PGEE_TRY ImGui::RegisterMarkdownTagAlias(name, tmpl); Py_RETURN_NONE; PGEE_CATCH
}

static PyMethodDef methods[] = {
    {"text", text, METH_O, "text(markdown): ImGui::MD::Text (TextMD) -- Markdown with ImGee's tags, GFM tables and callouts."},
    {"text_wrapped", text_wrapped, METH_O, "text_wrapped(markdown): ImGui::MD::TextWrapped (TextWrappedMD)."},
    {"text_link", text_link, METH_O, "text_link(markdown) -> clicked: Markdown containing a link, e.g. '[Docs](https://...)'."},
    {"register_tag", register_tag, METH_VARARGS,
     "register_tag(name, handler): <name param>text</name> calls handler(text, param) while rendering."},
    {"register_style_tag", register_style_tag, METH_VARARGS,
     "register_style_tag(name, params): <name>text</name> styled by params, e.g. ('alert', 'bg=#ff4444 fg=#ffffff bold')."},
    {"register_tag_alias", register_tag_alias, METH_VARARGS,
     "register_tag_alias(name, template): <name>..</name> expands to template ({text}/%s and {param}/%p placeholders)."},
    {"register_memory_image", register_memory_image, METH_VARARGS,
     "register_memory_image(name, data) -> (ok, width, height): PNG/JPEG/BMP/GIF/TGA bytes, usable as\n"
     "![alt](name), <icon name> and icon=name on badges and pills, and with image(name)."},
    {"unregister_memory_image", unregister_memory_image, METH_O, NULL},
    {"has_memory_image", has_memory_image, METH_O, NULL},
    {"image", PGEE_KW image, METH_VARARGS | METH_KEYWORDS, "image(name, size=None) -> bool: imgui.image() of a registered memory image."},
    {NULL, NULL, 0, NULL}
};

int pgee_init_markdown(PyObject* m) {
    ImGui::SetNamedTextureResolver(&resolve_named);
    ImGui::SetDefaultMarkdownImageCallback(&image_callback);    // replaces ImGee's disk/network image service
    return PyModule_AddFunctions(m, methods);
}
