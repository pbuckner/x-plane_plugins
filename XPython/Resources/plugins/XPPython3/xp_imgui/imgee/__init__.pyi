# Type stub for xp_imgui.imgee (the package; the features are in its submodules).
IMGEE_VERSION: str
IMGEE_VERSION_NUM: int

def live_contexts() -> int: ...
def set_dynamic_cursors_enabled(enabled: bool = True) -> None:
    """ImGee widgets' hover cursors on or off -- for every window (one global switch, not per window)."""
def get_dynamic_cursors_enabled() -> bool: ...
