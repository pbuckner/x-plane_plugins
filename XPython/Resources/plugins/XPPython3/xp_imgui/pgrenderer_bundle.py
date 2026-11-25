#####################################
# YOU SHOULD NOT NEED TO MODIFY THIS FILE
# Nor should you need to call it directly as it is normally called only
# by xp_imgui.Window() / AvionicsDevice().
#
# The ImGui 1.92+ twin of pgrenderer.py, for both imgui_bundle and XPPython3's own
# xp_imgui.imgui (same API; the module comes from the host's adapter): renders
# ImGui frames through xp.drawCalls(), touching NO OpenGL.
#
# Differences from pgrenderer.py, all because of ImGui 1.92+:
#  * The font atlas is a MANAGED texture. Rather than pulling pixels once, we
#    service imgui.get_platform_io().textures every frame (create / update /
#    destroy), as every 1.92+ backend must. xp.createTexture() cannot patch a
#    region, so a texture update re-uploads the whole texture under the same id.
#  * Draw lists are read from ImDrawList.vtx_buffer / idx_buffer / cmd_buffer.
#  * ImDrawCmd.vtx_offset is passed through to xp.drawCalls().

from typing import Any, Self
import ctypes


from XPPython3 import xp



def _bufferAt(address: int, nbytes: int) -> Any:
    """Zero-copy buffer-protocol view onto memory ImGui already owns. Valid only
    while the draw data is alive: never retain one past the render call."""
    return (ctypes.c_char * nbytes).from_address(address)


class XPPanelGraphicsRenderer:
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

        # ImGui identifies textures by an integer; xp.drawCalls wants a capsule.
        # Keys start at 1: ImGui treats 0 as "no texture".
        self._textures: dict[int, Any] = {}
        self._nextTextureKey = 1

        self._warnedIndexRange = False
        self._warnedDisplayPos = False

        if self._indexSize not in (2, 4):
            raise RuntimeError(f"unsupported imgui.INDEX_SIZE {self._indexSize}; expected 2 or 4")

        # Upload the font atlas now, outside any draw callback.
        self.refresh_font_texture()

    # ---- textures ------------------------------------------------------------

    def registerTexture(self: Self, rgba: bytes, width: int, height: int) -> int:
        """Upload an RGBA8 image; return the integer key to use as an ImGui
        texture id (imgui.ImTextureRef(key)). Same contract as pgrenderer.py."""
        key = self._nextTextureKey
        self._nextTextureKey += 1
        self._textures[key] = xp.createTexture(rgba, width, height)
        return key

    def destroyTexture(self: Self, key: int) -> None:
        tex = self._textures.pop(key, None)
        if tex is not None:
            xp.destroyTexture(tex)

    def refresh_font_texture(self: Self) -> None:
        """Service ImGui's managed textures (including the font atlas)."""
        for tex in self.imgui.get_platform_io().textures:
            if tex.status != self.imgui.ImTextureStatus.ok:
                self._updateTexture(tex)

    def _updateTexture(self: Self, tex: Any) -> None:
        status = tex.status
        if status in (self.imgui.ImTextureStatus.want_create, self.imgui.ImTextureStatus.want_updates):
            # xp.createTexture() takes RGBA8 only (ImGui 1.92+ always supplies rgba32)
            # and cannot patch a sub-rect, so (re)upload the whole texture.
            rgba = bytes(tex.get_pixels_array())
            handle = xp.createTexture(rgba, tex.width, tex.height)
            if status == self.imgui.ImTextureStatus.want_create:
                key = self._nextTextureKey
                self._nextTextureKey += 1
                tex.set_tex_id(key)
            else:
                key = tex.tex_id
                old = self._textures.get(key)
                if old is not None:
                    xp.destroyTexture(old)
            self._textures[key] = handle
            tex.status = self.imgui.ImTextureStatus.ok
        elif status == self.imgui.ImTextureStatus.want_destroy:
            self.destroyTexture(tex.tex_id)
            tex.set_tex_id(0)
            tex.status = self.imgui.ImTextureStatus.destroyed

    def shutdown(self: Self) -> None:
        """Release every texture. Called while the imgui context is still alive.

        NOTE -- RETAINED DRAWINGS (SDK440_b4+): destroying a texture that a retained
        drawing still uses is undefined behavior. This renderer submits only
        immediate-mode xp.drawCalls(), so freeing everything here is safe. A future
        retained-ImGui feature MUST destroy its retained drawings BEFORE this.
        """
        for key in list(self._textures):
            self.destroyTexture(key)
        try:
            for tex in self.imgui.get_platform_io().textures:
                tex.set_tex_id(0)
                tex.status = self.imgui.ImTextureStatus.destroyed
            self.io.backend_flags &= ~self.imgui.BackendFlags_.renderer_has_textures
        except Exception:  # pylint: disable=broad-except
            pass   # context already gone; nothing left to detach

    # ---- rendering -----------------------------------------------------------

    def render(self: Self, draw_data: Any) -> None:
        # Textures first: ImGui may have asked for a new/updated font atlas this frame.
        self.refresh_font_texture()

        display_width, display_height = self.io.display_size.x, self.io.display_size.y
        if not display_width or not display_height:
            return

        # No scale_clip_rects(): xp.drawCalls wants window-LOCAL LOGICAL pixels.
        if not self._warnedDisplayPos:
            pos = draw_data.display_pos
            if (pos.x, pos.y) != (0.0, 0.0):
                xp.log(f"[xp_imgui] display_pos is ({pos.x}, {pos.y}), expected (0, 0); "
                       "panel-graphics positions will be offset")
                self._warnedDisplayPos = True

        originX, originY = self.window.panelOrigin()
        xp.transformPush()
        try:
            xp.transformTranslate(originX, originY)
            xp.transformScale(1.0, -1.0)          # Y down, as ImGui expects
            self._drawLists(draw_data, display_width, display_height)
        finally:
            xp.transformPop()

    def _drawLists(self: Self, draw_data: Any, display_width: float,
                   display_height: float) -> None:
        for cmdList in draw_data.cmd_lists:
            vtxCount = cmdList.vtx_buffer.size()
            idxCount = cmdList.idx_buffer.size()
            if not vtxCount or not idxCount:
                continue

            vertices = _bufferAt(cmdList.vtx_buffer.data_address(), vtxCount * self._vertexSize)
            indices = _bufferAt(cmdList.idx_buffer.data_address(), idxCount * self._indexSize)

            calls = []
            for command in cmdList.cmd_buffer:
                scissor = self._clipRect(command.clip_rect, display_width, display_height)
                if scissor is not None and command.elem_count:
                    calls.append((self._textures.get(command.tex_ref.get_tex_id()),
                                  scissor,
                                  command.idx_offset,
                                  command.elem_count,
                                  command.vtx_offset))

            if calls:
                try:
                    xp.drawCalls(vertices, indices, calls, indexSize=self._indexSize)
                except ValueError:
                    # An index above 65535: the C side refuses to narrow it.
                    self._warnIndexRange()

    def _warnIndexRange(self: Self) -> None:
        if not self._warnedIndexRange:
            xp.log("[xp_imgui] draw list has an index above 65535; XPLMDrawCalls is "
                   "uint16-only. Draw list skipped. Reduce what is drawn in one window.")
            self._warnedIndexRange = True

    @staticmethod
    def _clipRect(clip_rect: Any, display_width: float, display_height: float):
        """ImGui clip rect -> XPLMDrawCall_t scissor, or None if it clips everything.
        Only a clamp: ImGui uses very large values to mean 'no clipping'."""
        x, y, z, w = clip_rect
        left = max(0.0, min(float(x), display_width))
        top = max(0.0, min(float(y), display_height))
        right = max(0.0, min(float(z), display_width))
        bottom = max(0.0, min(float(w), display_height))
        if right <= left or bottom <= top:
            return None
        return (left, top, right, bottom)
