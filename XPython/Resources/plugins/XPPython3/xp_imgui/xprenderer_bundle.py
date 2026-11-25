#####################################
# YOU SHOULD NOT NEED TO MODIFY THIS FILE
# Nor should you need to call it directly as it is normally called only
# by xp_imgui.Window(). You should be using xp_imgui.Window()
#
# The ImGui 1.92+ twin of xprenderer.py, for both imgui_bundle and XPPython3's own
# xp_imgui.imgui (same API; the module comes from the host's adapter): connects it with X-Plane's
# OpenGL using the fixed-function pipeline (imgui_bundle ships only a
# programmable-pipeline renderer, which is not what we want in X-Plane's
# GL state, so this is standalone rather than a subclass).
#
# It is modeled after the FlyWithLua integration at
#   https://github.com/X-Friese/FlyWithLua/blob/master/src/FloatingWindows/
#
# Fonts: ImGui 1.92+ manages the font atlas as a texture we must service every
# frame (create / update / destroy). Texture numbers come from
# xp.generateTextureNumbers() and are bound with xp.bindTexture2d(), as in
# xprenderer.py, never glGenTextures().

import ctypes
try:
    import OpenGL.GL as GL
except ImportError:
    print("[XPPython3] OpenGL not found. Use XPPython3 Pip Package Installer to install 'PyOpenGL' package and restart.")
    raise

from XPPython3 import xp
from typing import Any, Self



class XPRenderer:
    def __init__(self: Self, window: Any) -> None:
        # The imgui module this window draws with: imgui_bundle's, or XPPython3's own
        # (xp_imgui.imgui). Both have the same API; the host's adapter knows which.
        self.imgui = window.adapter.imgui
        self._vertexSize = self.imgui.VERTEX_SIZE
        self._indexSize = self.imgui.INDEX_SIZE
        if not self.imgui.get_current_context():
            raise RuntimeError("No valid ImGui context. Use imgui.create_context() first "
                               "and/or self.imgui.set_current_context().")
        self.window = window
        self.io = self.imgui.get_io()
        self.io.delta_time = 1.0 / 60.0
        self.io.backend_flags |= self.imgui.BackendFlags_.renderer_has_textures
        self.io.backend_flags |= self.imgui.BackendFlags_.renderer_has_vtx_offset
        self._glTextures: set[int] = set()
        self._pendingDelete: list[int] = []         # destroyed next frame, not this one (as ImgWindow does)

    # ---- textures ------------------------------------------------------------

    def refresh_font_texture(self: Self) -> None:
        if self._pendingDelete:                     # textures ImGui retired last frame
            GL.glDeleteTextures(len(self._pendingDelete), self._pendingDelete)
            self._pendingDelete = []
        for tex in self.imgui.get_platform_io().textures:
            if tex.status != self.imgui.ImTextureStatus.ok:
                self._updateTexture(tex)

    def _updateTexture(self: Self, tex: Any) -> None:
        status = tex.status
        if status == self.imgui.ImTextureStatus.want_create:
            numbers = xp.generateTextureNumbers(1)
            if not numbers:
                xp.log("[xp_imgui] generateTextureNumbers() failed")
                return
            glId = numbers[0]
            xp.bindTexture2d(glId, 0)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
            GL.glPixelStorei(GL.GL_UNPACK_ROW_LENGTH, 0)
            GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA, tex.width, tex.height, 0,
                            GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, tex.get_pixels_array())
            self._glTextures.add(glId)
            tex.set_tex_id(glId)
            tex.status = self.imgui.ImTextureStatus.ok
        elif status == self.imgui.ImTextureStatus.want_updates:
            xp.bindTexture2d(tex.tex_id, 0)
            GL.glPixelStorei(GL.GL_UNPACK_ROW_LENGTH, tex.width)
            full = tex.get_pixels_array()
            for r in tex.updates:
                offset = (r.y * tex.width + r.x) * tex.bytes_per_pixel
                GL.glTexSubImage2D(GL.GL_TEXTURE_2D, 0, r.x, r.y, r.w, r.h,
                                   GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, full[offset:])
            GL.glPixelStorei(GL.GL_UNPACK_ROW_LENGTH, 0)
            tex.status = self.imgui.ImTextureStatus.ok
        elif status == self.imgui.ImTextureStatus.want_destroy:
            glId = tex.tex_id
            if glId in self._glTextures:
                self._pendingDelete.append(glId)    # a draw command of this frame may still name it
                self._glTextures.discard(glId)
            tex.set_tex_id(0)
            tex.status = self.imgui.ImTextureStatus.destroyed

    def shutdown(self: Self) -> None:
        """Release every texture. Must be called while the imgui context is still
        alive and from a live GL context."""
        for glId in list(self._glTextures) + self._pendingDelete:
            GL.glDeleteTextures(1, [glId])
        self._glTextures.clear()
        self._pendingDelete = []
        try:
            for tex in self.imgui.get_platform_io().textures:
                tex.set_tex_id(0)
                tex.status = self.imgui.ImTextureStatus.destroyed
            self.io.backend_flags &= ~self.imgui.BackendFlags_.renderer_has_textures
        except Exception:  # pylint: disable=broad-except
            pass   # context already gone; nothing left to detach

    # ---- rendering -----------------------------------------------------------

    def render(self: Self, draw_data: Any) -> None:
        window = self.window
        geom = xp.getWindowGeometry(window.windowID)
        if geom is None:
            return
        (mLeft, mTop, _mRight, _mBottom) = geom

        self.refresh_font_texture()

        display_width, display_height = self.io.display_size.x, self.io.display_size.y
        if int(display_width) == 0 or int(display_height) == 0:
            return

        # (display_framebuffer_scale is always 1.0 from the host, so there is no
        #  scale_clip_rects() here.)

        xp.setGraphicsState(0, 1, 0, 1, 1, 0, 0)

        GL.glPushClientAttrib(GL.GL_CLIENT_ALL_ATTRIB_BITS)
        GL.glPushAttrib(GL.GL_ENABLE_BIT | GL.GL_COLOR_BUFFER_BIT | GL.GL_TRANSFORM_BIT)
        GL.glDisable(GL.GL_CULL_FACE)
        GL.glEnable(GL.GL_SCISSOR_TEST)
        GL.glEnableClientState(GL.GL_VERTEX_ARRAY)
        GL.glEnableClientState(GL.GL_TEXTURE_COORD_ARRAY)
        GL.glEnableClientState(GL.GL_COLOR_ARRAY)
        GL.glEnable(GL.GL_TEXTURE_2D)

        # (don't set viewport -- we'll use scale and translate to position correctly)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glPushMatrix()
        GL.glScalef(1.0, -1.0, 1.0)
        GL.glTranslatef(mLeft, -mTop, 0.0)

        gltype = GL.GL_UNSIGNED_SHORT if self._indexSize == 2 else GL.GL_UNSIGNED_INT

        for cmdList in draw_data.cmd_lists:
            vtxBase = cmdList.vtx_buffer.data_address()
            idxBase = cmdList.idx_buffer.data_address()

            for command in cmdList.cmd_buffer:
                # vtx_offset: indices are relative to it, so move the vertex pointers.
                vtx = vtxBase + command.vtx_offset * self._vertexSize
                GL.glVertexPointer(2, GL.GL_FLOAT, self._vertexSize,
                                   ctypes.c_void_p(vtx + self.imgui.VERTEX_BUFFER_POS_OFFSET))
                GL.glTexCoordPointer(2, GL.GL_FLOAT, self._vertexSize,
                                     ctypes.c_void_p(vtx + self.imgui.VERTEX_BUFFER_UV_OFFSET))
                GL.glColorPointer(4, GL.GL_UNSIGNED_BYTE, self._vertexSize,
                                  ctypes.c_void_p(vtx + self.imgui.VERTEX_BUFFER_COL_OFFSET))

                # ALWAYS bind through XPLM, never glBindTexture: it selects texture unit 0 and keeps
                # X-Plane's own binding cache in step. A raw bind lands on whichever unit X-Plane left
                # active, and every glyph then samples the wrong texture (solid white squares).
                xp.bindTexture2d(command.tex_ref.get_tex_id(), 0)
                x, y, z, w = command.clip_rect

                bLeft, bTop = window.translateImguiToBoxel(x, y)
                bRight, bBottom = window.translateImguiToBoxel(z, w)
                nLeft, nTop = window.boxelsToNative(bLeft, bTop)
                nRight, nBottom = window.boxelsToNative(bRight, bBottom)

                GL.glScissor(int(nLeft), int(nBottom), int(nRight - nLeft), int(nTop - nBottom))
                GL.glDrawElements(GL.GL_TRIANGLES, command.elem_count, gltype,
                                  ctypes.c_void_p(idxBase + command.idx_offset * self._indexSize))

        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glPopMatrix()
        xp.bindTexture2d(0, 0)                      # leave no atlas bound behind us
        GL.glDisableClientState(GL.GL_COLOR_ARRAY)
        GL.glDisableClientState(GL.GL_TEXTURE_COORD_ARRAY)
        GL.glDisableClientState(GL.GL_VERTEX_ARRAY)
        GL.glPopAttrib()
        GL.glPopClientAttrib()
