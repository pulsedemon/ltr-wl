"""Minimal type stubs for the glfw package (no upstream stubs available)."""

from collections.abc import Callable

# --- Constants ---
TRUE: int
FALSE: int
FLOATING: int
RESIZABLE: int
DECORATED: int
CONTEXT_VERSION_MAJOR: int
CONTEXT_VERSION_MINOR: int
OPENGL_PROFILE: int
OPENGL_CORE_PROFILE: int
OPENGL_FORWARD_COMPAT: int
PRESS: int
KEY_ESCAPE: int
KEY_Q: int
KEY_S: int
KEY_F: int
MOUSE_BUTTON_LEFT: int

# --- Init / Terminate ---
def init() -> bool: ...
def terminate() -> None: ...

# --- Monitor ---
def get_primary_monitor() -> object: ...
def get_monitor_workarea(monitor: object) -> tuple[int, int, int, int]: ...

# --- Window ---
def create_window(
    width: int,
    height: int,
    title: str,
    monitor: object,
    share: object = ...,
) -> object: ...
def destroy_window(window: object) -> None: ...
def set_window_pos(window: object, x: int, y: int) -> None: ...
def window_should_close(window: object) -> bool: ...
def window_hint(hint: int, value: int) -> None: ...

# --- Context ---
def make_context_current(window: object) -> None: ...
def swap_interval(interval: int) -> None: ...
def swap_buffers(window: object) -> None: ...

# --- Input ---
def poll_events() -> None: ...
def get_time() -> float: ...
def set_key_callback(window: object, callback: Callable[..., None]) -> None: ...
def set_mouse_button_callback(
    window: object,
    callback: Callable[..., None],
) -> None: ...
