"""GLFW window creation, staggered spawning, per-window rendering."""

from __future__ import annotations

import ctypes
import ctypes.util
import math
import random
import sys
import time as _time
from collections import deque
from dataclasses import dataclass
from typing import Literal, NewType

import glfw
import moderngl as _mgl
import numpy as np
import numpy.typing as npt

from . import audio, io_npy, layout, macos_always_on_top
from .render import GlyphUniforms, Renderer, SceneUniforms
from .scene import BaseUniforms, Scene

GlfwWindow = NewType("GlfwWindow", object)

APP_NAME = "thisisnotavirus"
WIDTH = 128
HEIGHT = 128
FLASH_FRAMES = 8  # click-feedback flash duration in render ticks
# round-robin; each window renders once every N frames
# (e.g. ~15 FPS per window if the loop runs at 60 FPS)
NUM_RENDER_GROUPS = 4


@dataclass
class GlitchState:
    """Active glitch effect on a window."""

    frames_remaining: int
    mode: Literal["black", "static", "freeze"]

    def __post_init__(self) -> None:
        if self.frames_remaining <= 0:
            msg = f"frames_remaining must be positive, got {self.frames_remaining}"
            raise ValueError(msg)

    def tick(self) -> bool:
        """Decrement counter; return True while glitch is still active."""
        self.frames_remaining -= 1
        return self.frames_remaining > 0


@dataclass(frozen=True)
class WindowHandle:
    """GLFW window + ModernGL renderer pair (always created together)."""

    window: GlfwWindow
    renderer: Renderer


@dataclass
class WindowState:
    """Per-window metadata for rendering and spawning."""

    kind: Literal["letter", "noise"]
    x: int
    y: int
    char: str  # the character (letter windows only, "" for noise)
    original_char: str  # original character for mutation revert
    seed: float
    hue_offset: float
    speed: float  # time multiplier (noise: 0.5-2.0, letter: 1.0)
    spawn_time: float
    drift_phase_x: float = 0.0
    drift_phase_y: float = 0.0
    glitch: GlitchState | None = None
    col: int = 0
    row: int = 0
    render_group: int = 0
    mutate_frames_remaining: int = 0
    flash_remaining: int = 0
    handle: WindowHandle | None = None
    win_addr: int = 0
    dead: bool = False
    drift_offset_x: int = 0
    drift_offset_y: int = 0
    drift_next_update_at: float = 0.0

    def __post_init__(self) -> None:
        if self.kind == "letter" and len(self.char) != 1:
            msg = f"letter window requires single char, got {self.char!r}"
            raise ValueError(msg)
        if self.kind == "noise" and self.char != "":
            msg = f"noise window must have empty char, got {self.char!r}"
            raise ValueError(msg)

    def mutate_char(self, new_char: str, revert_frames: int) -> None:
        """Temporarily replace this letter's character."""
        if self.kind != "letter":
            msg = "only letter windows can mutate char"
            raise ValueError(msg)
        if len(new_char) != 1:
            msg = f"char must be single character, got {new_char!r}"
            raise ValueError(msg)
        self.char = new_char
        self.mutate_frames_remaining = revert_frames

    def respawn(
        self,
        seed: float,
        hue_offset: float,
        speed: float,
        position: tuple[int, int, int, int],
        drift_phase_x: float,
        drift_phase_y: float,
    ) -> None:
        """Reset visual parameters for a noise window respawn."""
        if self.kind != "noise":
            msg = "respawn() is only valid for noise windows"
            raise ValueError(msg)
        self.seed = seed
        self.hue_offset = hue_offset
        self.speed = speed
        self.x, self.y, self.col, self.row = position
        self.drift_phase_x = drift_phase_x
        self.drift_phase_y = drift_phase_y
        self.glitch = None


def _set_macos_menu_bar_name(name: str) -> None:
    """Set the macOS application menu bar name to *name*.

    Overwrites the application submenu title (index 0) and replaces the
    first occurrence of 'python' or 'Python' in each item title within
    that submenu.  Must be called after GLFW has created its first window
    (which triggers menu bar creation).  On non-macOS platforms, returns
    silently.  If the Objective-C runtime cannot be loaded, logs a warning
    to stderr and returns.  Logs a warning if the runtime loads but Cocoa
    calls fail; includes a full traceback for runtime-phase errors.
    """
    if sys.platform != "darwin":
        return
    objc_path = ctypes.util.find_library("objc")
    if objc_path is None:
        print("_set_macos_menu_bar_name: objc library not found", file=sys.stderr)
        return
    try:
        objc = ctypes.cdll.LoadLibrary(objc_path)
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]

        _msg = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(
            ("objc_msgSend", objc)
        )
        _msg_ptr = ctypes.CFUNCTYPE(
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p
        )(("objc_msgSend", objc))
        _msg_long = ctypes.CFUNCTYPE(
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long
        )(("objc_msgSend", objc))
        _msg_count = ctypes.CFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p)(
            ("objc_msgSend", objc)
        )
        _msg_char_p = ctypes.CFUNCTYPE(
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p
        )(("objc_msgSend", objc))
        _msg_utf8 = ctypes.CFUNCTYPE(ctypes.c_char_p, ctypes.c_void_p, ctypes.c_void_p)(
            ("objc_msgSend", objc)
        )
    except (OSError, AttributeError) as exc:
        print(
            f"_set_macos_menu_bar_name: failed to load objc runtime: {exc}",
            file=sys.stderr,
        )
        return

    try:
        sel = objc.sel_registerName

        def _nsstring(s: str) -> ctypes.c_void_p:
            return ctypes.c_void_p(
                _msg_char_p(
                    objc.objc_getClass(b"NSString"),
                    sel(b"stringWithUTF8String:"),
                    s.encode(),
                )
            )

        ns_app = _msg(objc.objc_getClass(b"NSApplication"), sel(b"sharedApplication"))
        main_menu = _msg(ns_app, sel(b"mainMenu"))
        if not main_menu:
            print(
                "_set_macos_menu_bar_name: no mainMenu",
                file=sys.stderr,
            )
            return
        app_item = _msg_long(main_menu, sel(b"itemAtIndex:"), 0)
        if not app_item:
            print(
                "_set_macos_menu_bar_name: no item at index 0",
                file=sys.stderr,
            )
            return
        app_menu = _msg(app_item, sel(b"submenu"))
        if not app_menu:
            print(
                "_set_macos_menu_bar_name: no submenu",
                file=sys.stderr,
            )
            return

        # Rename the submenu title (the bold name in the menu bar)
        _msg_ptr(app_menu, sel(b"setTitle:"), _nsstring(name))

        # Rename individual items ("About python" → "About <name>", etc.)
        count = _msg_count(app_menu, sel(b"numberOfItems"))
        for i in range(count):
            item = _msg_long(app_menu, sel(b"itemAtIndex:"), i)
            if not item:
                continue
            title_ns = _msg(item, sel(b"title"))
            if not title_ns:
                continue
            raw = _msg_utf8(title_ns, sel(b"UTF8String"))
            if raw is None:
                continue
            old_title = raw.decode("utf-8")
            for proc_name in ("python", "Python"):
                if proc_name in old_title:
                    _msg_ptr(
                        item,
                        sel(b"setTitle:"),
                        _nsstring(old_title.replace(proc_name, name)),
                    )
                    break
    except (ctypes.ArgumentError, TypeError, ValueError, OSError) as exc:
        import traceback

        print(
            f"_set_macos_menu_bar_name: error renaming menu items: {exc}\n"
            + traceback.format_exc(),
            file=sys.stderr,
        )
        return


def _make_scene_values(base: BaseUniforms, ws: WindowState) -> SceneUniforms:
    """Build scene uniform values from base uniforms + per-window offsets."""
    t = base.t * ws.speed
    rot_angle = t * 0.5 + ws.seed
    hue = (base.hue + ws.hue_offset) % math.tau
    flash = ws.flash_remaining / FLASH_FRAMES if ws.flash_remaining > 0 else 0.0
    return SceneUniforms(
        u_time=t,
        u_seed=ws.seed,
        u_chaos=base.chaos,
        u_chaos_clock=base.chaos_clock,
        u_hue=hue,
        u_rot_cos=math.cos(rot_angle),
        u_rot_sin=math.sin(rot_angle),
        u_flash=flash,
    )


def _make_glyph_values(base: BaseUniforms, ws: WindowState) -> GlyphUniforms:
    """Build glyph uniform values from base uniforms + per-window offsets."""
    t = base.t * ws.speed
    hue = (base.hue + ws.hue_offset) % math.tau
    flash = ws.flash_remaining / FLASH_FRAMES if ws.flash_remaining > 0 else 0.0
    return GlyphUniforms(
        u_time=t,
        u_seed=ws.seed,
        u_chaos_clock=base.chaos_clock,
        u_hue=hue,
        u_char=float(ord(ws.char)),
        u_flash=flash,
    )


def _win_addr(win: object) -> int:
    """Return the stable native pointer address of a GLFW window handle."""
    try:
        addr = ctypes.cast(win, ctypes.c_void_p).value  # type: ignore[arg-type]
    except ctypes.ArgumentError as exc:
        msg = f"invalid GLFW window handle: {exc}"
        raise ValueError(msg) from exc
    if addr is None:
        msg = "GLFW window handle is null"
        raise ValueError(msg)
    return addr


def _handle_render_error(ws: WindowState) -> None:
    """Release GPU resources and destroy the GLFW window after a render error."""
    if ws.handle is not None:
        try:
            glfw.make_context_current(ws.handle.window)
            ws.handle.renderer.release()
        except (OSError, _mgl.Error) as exc:
            print(
                f"Render cleanup error ({ws.kind} {ws.col},{ws.row}): {exc}",
                file=sys.stderr,
            )
        try:
            glfw.destroy_window(ws.handle.window)
        except OSError as exc:
            print(
                f"Window destroy error ({ws.kind} {ws.col},{ws.row}): {exc}",
                file=sys.stderr,
            )
    ws.handle = None
    ws.dead = True


def _tick_window_state(ws: WindowState) -> bool:
    """Advance transient render state.

    Returns True when the current glitch mode should short-circuit drawing.
    """
    if ws.kind == "letter" and ws.mutate_frames_remaining > 0:
        ws.mutate_frames_remaining -= 1
        if ws.mutate_frames_remaining == 0:
            ws.char = ws.original_char

    if ws.glitch is None:
        return False

    glitch_mode = ws.glitch.mode
    still_active = ws.glitch.tick()
    if not still_active:
        ws.glitch = None
    return glitch_mode != "freeze"


def _render_glitch_frame(ws: WindowState, *, tick: bool) -> bool:
    """Render the current glitch frame; return True when rendering is complete."""
    if ws.handle is None or ws.glitch is None:
        return False
    glitch_mode = ws.glitch.mode
    should_swap = _tick_window_state(ws) if tick else glitch_mode != "freeze"
    if glitch_mode == "black":
        ws.handle.renderer.ctx.clear(0.0, 0.0, 0.0)
        glfw.swap_buffers(ws.handle.window)
    elif glitch_mode == "static":
        g = random.random() * 0.5
        ws.handle.renderer.ctx.clear(g, g, g)
        glfw.swap_buffers(ws.handle.window)
    else:
        return not should_swap
    return True


def _render_window(
    ws: WindowState,
    base_tuple: BaseUniforms,
    cc: float,
    *,
    advance_state: bool = True,
) -> None:
    """Render one frame for a window, ticking mutation/glitch/flash timers.

    Callers should pre-filter windows where *ws.handle* is None for
    performance.  Exits early for safety if handle is None.
    May randomly trigger a new glitch sequence when *cc* > 0.
    """
    if ws.handle is None:
        return
    h = ws.handle
    glfw.make_context_current(h.window)

    # Glitch-out handling
    if ws.glitch is not None and _render_glitch_frame(ws, tick=advance_state):
        if ws.flash_remaining > 0:
            ws.flash_remaining -= 1
        return

    # ~2% chance per unit chaos per render tick
    if cc > 0.0 and random.random() < cc * 0.02:
        # 5-15 render ticks (~0.3-1s at 60fps / NUM_RENDER_GROUPS)
        ws.glitch = GlitchState(
            frames_remaining=random.randint(5, 15),
            mode=random.choice(["black", "static", "freeze"]),
        )

    if ws.kind == "letter":
        values = _make_glyph_values(base_tuple, ws)
    else:
        values = _make_scene_values(base_tuple, ws)
    h.renderer.draw_fast(values)
    glfw.swap_buffers(h.window)

    if ws.flash_remaining > 0:
        ws.flash_remaining -= 1


def _try_render_window(
    ws: WindowState,
    base_tuple: BaseUniforms,
    cc: float,
    *,
    advance_state: bool = True,
) -> None:
    """Render one window, catching and handling GPU errors."""
    try:
        _render_window(ws, base_tuple, cc, advance_state=advance_state)
    except (_mgl.Error, OSError) as exc:
        print(
            f"Render error ({ws.kind} {ws.col},{ws.row}): {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        _handle_render_error(ws)


def _make_window_state(
    kind: Literal["letter", "noise"],
    x: int,
    y: int,
    col: int,
    row: int,
    spawn_time: float,
    char: str = "",
) -> WindowState:
    """Create a WindowState with randomized visual parameters."""
    return WindowState(
        kind=kind,
        x=x,
        y=y,
        char=char,
        original_char=char,
        seed=random.uniform(0.0, 100.0),
        hue_offset=random.uniform(0.0, math.tau),
        speed=random.uniform(0.5, 2.0) if kind == "noise" else 1.0,
        spawn_time=spawn_time,
        col=col,
        row=row,
        drift_phase_x=random.uniform(0.0, math.tau),
        drift_phase_y=random.uniform(0.0, math.tau),
    )


def _spawn_window(ws: WindowState, share: GlfwWindow | None = None) -> bool:
    """Create a GLFW window + renderer for the given WindowState.

    If *share* is provided, the new window shares the GL object namespace
    (textures, buffers) with the share window via GLFW context sharing.
    Each window still creates its own ModernGL context, shader program,
    and buffer objects.
    """
    win = GlfwWindow(glfw.create_window(WIDTH, HEIGHT, APP_NAME, None, share))
    if not win:
        print(
            f"_spawn_window: glfw.create_window failed for {ws.kind!r}"
            f" at ({ws.x}, {ws.y})",
            file=sys.stderr,
        )
        return False
    glfw.set_window_pos(win, ws.x, ws.y)
    glfw.make_context_current(win)
    glfw.swap_interval(0)

    # HACK: Reset ModernGL's cached default context so create_context()
    # binds to this window.  Accesses private API; may break on upgrades.
    _store = getattr(_mgl, "_store", None)
    if _store is None or not hasattr(_store, "default_context"):
        print(
            f"_spawn_window: ModernGL {getattr(_mgl, '__version__', '?')} internal API "
            "(_store.default_context) not found — cannot isolate GL context; "
            "consider pinning moderngl<6",
            file=sys.stderr,
        )
        glfw.destroy_window(win)
        return False
    _store.default_context = None

    frag = "glyph.frag" if ws.kind == "letter" else "scene.frag"
    try:
        renderer = Renderer(WIDTH, HEIGHT, frag=frag)
    except (_mgl.Error, OSError, ValueError) as exc:
        print(
            f"_spawn_window: shader {frag!r} for {ws.kind!r} "
            f"at col={ws.col},row={ws.row}: {exc}",
            file=sys.stderr,
        )
        glfw.destroy_window(win)
        return False
    ws.handle = WindowHandle(window=win, renderer=renderer)
    return True


def _refresh_share_window(
    active: list[WindowState],
    share_window: GlfwWindow | None,
) -> GlfwWindow | None:
    """Return a valid share window, or None if no live windows remain."""
    for ws in active:
        if ws.handle is not None and ws.handle.window == share_window:
            return share_window
    for ws in active:
        if ws.handle is not None:
            return ws.handle.window
    return None


def _add_free_cell(
    free_cells: list[tuple[int, int]],
    free_cell_index: dict[tuple[int, int], int],
    cell: tuple[int, int],
) -> None:
    """Add a free cell if it is not already tracked."""
    if cell in free_cell_index:
        return
    free_cell_index[cell] = len(free_cells)
    free_cells.append(cell)


def _remove_free_cell(
    free_cells: list[tuple[int, int]],
    free_cell_index: dict[tuple[int, int], int],
    cell: tuple[int, int],
) -> None:
    """Remove a free cell in O(1) if present."""
    idx = free_cell_index.pop(cell, None)
    if idx is None:
        return
    last = free_cells.pop()
    if idx == len(free_cells):
        return
    free_cells[idx] = last
    free_cell_index[last] = idx


def _grid_position_for_cell(
    screen_x: int,
    screen_y: int,
    screen_w: int,
    screen_h: int,
    cell: tuple[int, int],
) -> layout.GridPosition:
    """Convert a grid cell to a jittered pixel position."""
    origin_x, origin_y, _cols, _rows = layout.grid_origin(
        screen_x, screen_y, screen_w, screen_h
    )
    col, row = cell
    x = origin_x + col * layout.TILE + random.randint(-layout.JITTER, layout.JITTER)
    y = origin_y + row * layout.TILE + random.randint(-layout.JITTER, layout.JITTER)
    return layout.GridPosition(x, y, col, row)


def _pick_noise_respawn_position(
    free_cells: list[tuple[int, int]],
    screen_x: int,
    screen_y: int,
    screen_w: int,
    screen_h: int,
    *,
    window: WindowState,
) -> layout.GridPosition:
    """Choose a respawn cell from cached free cells, allowing the current cell."""
    choices = free_cells if free_cells else [(window.col, window.row)]
    if free_cells:
        cell = random.choice([*choices, (window.col, window.row)])
    else:
        cell = (window.col, window.row)
    return _grid_position_for_cell(screen_x, screen_y, screen_w, screen_h, cell)


def _windows_for_chaos_update(
    group_lists: list[list[WindowState]],
    current_group: int,
) -> list[WindowState]:
    """Return windows that need CPU-side chaos updates this frame."""
    result = [ws for ws in group_lists[current_group] if ws.handle is not None]
    for group_idx, group in enumerate(group_lists):
        if group_idx == current_group:
            continue
        result.extend(
            ws for ws in group if ws.flash_remaining > 0 and ws.handle is not None
        )
    return result


def _maybe_apply_drift(
    ws: WindowState,
    *,
    chaos_clock: float,
    t_now: float,
    update_interval: float,
) -> bool:
    """Apply drift only when the integer window position changes."""
    if ws.handle is None:
        return False
    previous_offset = (ws.drift_offset_x, ws.drift_offset_y)
    amp = chaos_clock * 8.0 * (0.5 if ws.kind == "letter" else 1.0)
    if amp < 1.0:
        if ws.drift_offset_x == 0 and ws.drift_offset_y == 0:
            return False
        ws.drift_offset_x = 0
        ws.drift_offset_y = 0
    else:
        if t_now < ws.drift_next_update_at:
            return False
        ws.drift_next_update_at = t_now + update_interval
        ws.drift_offset_x = int(amp * math.sin(t_now * 1.3 + ws.drift_phase_x))
        ws.drift_offset_y = int(amp * math.cos(t_now * 0.9 + ws.drift_phase_y))
        if previous_offset == (ws.drift_offset_x, ws.drift_offset_y):
            return False

    try:
        glfw.set_window_pos(
            ws.handle.window,
            ws.x + ws.drift_offset_x,
            ws.y + ws.drift_offset_y,
        )
    except OSError as exc:
        print(f"Chaos error ({ws.kind} {ws.col},{ws.row}): {exc}", file=sys.stderr)
        return False
    return True


def run(
    text: str,
    initial_state: npt.NDArray[np.float32] | None = None,
    *,
    profile: bool = False,
) -> None:
    if not glfw.init():
        raise RuntimeError("Failed to initialize GLFW")

    # Window hints
    glfw.window_hint(glfw.FLOATING, glfw.TRUE)
    glfw.window_hint(glfw.RESIZABLE, glfw.FALSE)
    glfw.window_hint(glfw.DECORATED, glfw.FALSE)
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, glfw.TRUE)

    # Screen dimensions
    monitor = glfw.get_primary_monitor()
    if monitor is None:
        glfw.terminate()
        msg = "No primary monitor detected — cannot determine screen layout"
        raise RuntimeError(msg)
    sx, sy, sw, sh = glfw.get_monitor_workarea(monitor)
    if sw <= 0 or sh <= 0:
        glfw.terminate()
        msg = f"Monitor work area has zero size ({sw}x{sh}) — cannot create grid"
        raise RuntimeError(msg)

    # --- Compute layout ---
    letter_positions, letter_cells = layout.compute_letter_positions(
        text, sx, sy, sw, sh
    )
    noise_positions = layout.compute_noise_positions(letter_cells, sx, sy, sw, sh)
    noise_times, letter_times = layout.assign_spawn_times(
        len(noise_positions), len(letter_positions)
    )
    total_cols, total_rows = layout.grid_dimensions(sw, sh)

    # --- Build WindowState list ---
    pending_list: list[WindowState] = []

    for i, (x, y, nc, nr) in enumerate(noise_positions):
        pending_list.append(_make_window_state("noise", x, y, nc, nr, noise_times[i]))

    for i, (ch, x, y, lc, lr) in enumerate(letter_positions):
        pending_list.append(
            _make_window_state("letter", x, y, lc, lr, letter_times[i], char=ch)
        )

    # Sort by spawn time, then convert to deque for O(1) popleft
    pending_list.sort(key=lambda ws: ws.spawn_time)
    pending: deque[WindowState] = deque(pending_list)

    active: list[WindowState] = []
    group_lists: list[list[WindowState]] = [[] for _ in range(NUM_RENDER_GROUPS)]
    share_window: GlfwWindow | None = None  # GL namespace donor for context sharing
    all_noise_cells = {
        (col, row)
        for row in range(total_rows)
        for col in range(total_cols)
        if (col, row) not in letter_cells
    }
    free_noise_cells = list(all_noise_cells)
    free_noise_index = {cell: idx for idx, cell in enumerate(free_noise_cells)}

    scene = Scene()
    if initial_state is not None:
        scene.from_array(initial_state)

    # Fail fast if ModernGL's internal API is missing (used by _spawn_window)
    _store = getattr(_mgl, "_store", None)
    if _store is None or not hasattr(_store, "default_context"):
        glfw.terminate()
        msg = (
            f"ModernGL {getattr(_mgl, '__version__', '?')} internal API "
            "(_store.default_context) not found — "
            "this version is incompatible; consider pinning moderngl<6"
        )
        raise RuntimeError(msg)

    # --- callbacks ---
    should_quit = False
    win_to_state: dict[int, WindowState] = {}

    def on_key(_win: object, key: int, _scancode: int, action: int, _mods: int) -> None:
        nonlocal should_quit
        if action != glfw.PRESS:
            return
        if key in (glfw.KEY_ESCAPE, glfw.KEY_Q):
            should_quit = True
        elif key == glfw.KEY_S:
            try:
                io_npy.save_preset("preset.npy", scene.to_array())
            except OSError as exc:
                print(f"Failed to save preset: {exc}", file=sys.stderr)
        elif key == glfw.KEY_F and active:
            ws0 = active[0]
            if ws0.handle is not None:
                try:
                    glfw.make_context_current(ws0.handle.window)
                    io_npy.dump_framebuffer(
                        ws0.handle.renderer.ctx, "frame.npy", WIDTH, HEIGHT
                    )
                except (OSError, _mgl.Error, ValueError, AttributeError) as exc:
                    print(f"Failed to dump frame: {exc}", file=sys.stderr)

    def on_mouse_button(win: object, button: int, action: int, _mods: int) -> None:
        if button != glfw.MOUSE_BUTTON_LEFT or action != glfw.PRESS:
            return
        try:
            ws = win_to_state.get(_win_addr(win))
        except ValueError as exc:
            print(f"on_mouse_button: {exc}", file=sys.stderr)
            return
        if ws is None:
            return
        ws.flash_remaining = FLASH_FRAMES
        try:
            audio.play_tone(ws.col, ws.row, total_rows, chaos=scene.chaos_clock)
        except OSError as exc:
            print(f"on_mouse_button: audio error: {exc}", file=sys.stderr)

    # --- main loop ---
    start_time = glfw.get_time()
    last_time = start_time
    on_top_set = False
    frame_number = 0
    fps_frame_count = 0
    fps_timer = start_time

    spawn_fail_count = 0
    _t0 = _t_poll = _t_chaos = 0.0

    try:
        while not should_quit:
            if profile:
                _t0 = _time.perf_counter()

            glfw.poll_events()

            now = glfw.get_time()
            dt = now - last_time
            last_time = now
            elapsed = now - start_time

            if profile:
                _t_poll = _time.perf_counter()

            # Spawn pending windows (share GL context with the first window)
            while pending and pending[0].spawn_time <= elapsed:
                ws = pending.popleft()
                if _spawn_window(ws, share=share_window):
                    assert ws.handle is not None
                    if share_window is None:
                        share_window = ws.handle.window
                        try:
                            _set_macos_menu_bar_name(APP_NAME)
                        except Exception as exc:
                            print(
                                f"Warning: failed to set menu bar name: {exc}",
                                file=sys.stderr,
                            )
                    glfw.set_key_callback(ws.handle.window, on_key)
                    glfw.set_mouse_button_callback(ws.handle.window, on_mouse_button)
                    ws.win_addr = _win_addr(ws.handle.window)
                    win_to_state[ws.win_addr] = ws
                    ws.render_group = len(active) % NUM_RENDER_GROUPS
                    if ws.kind == "noise":
                        _remove_free_cell(
                            free_noise_cells, free_noise_index, (ws.col, ws.row)
                        )
                    active.append(ws)
                    group_lists[ws.render_group].append(ws)
                else:
                    spawn_fail_count += 1

            # Elevate all windows after spawning completes
            if not on_top_set and not pending:
                if spawn_fail_count > 0:
                    print(
                        f"Warning: {spawn_fail_count} window(s) failed to spawn"
                        " — check stderr for details",
                        file=sys.stderr,
                    )
                if not active:
                    msg = "All window spawn attempts failed — check stderr for details"
                    raise RuntimeError(msg)
                if (
                    sys.platform == "darwin"
                    and active[0].handle
                    and macos_always_on_top.fallback_enabled()
                    and not macos_always_on_top.ensure_on_top(active[0].handle.window)
                ):
                    print(
                        "Warning: could not elevate windows to floating level",
                        file=sys.stderr,
                    )
                on_top_set = True

            # Check for close requests every 30 frames to amortize OS query cost
            if frame_number % 30 == 0 and any(
                glfw.window_should_close(ws.handle.window) for ws in active if ws.handle
            ):
                break

            scene.update(dt)
            cc = float(scene.chaos_clock)
            t_now = float(scene.t)

            current_group = frame_number % NUM_RENDER_GROUPS
            moved_windows = 0
            flashing_renders = 0
            chaos_windows = 0

            # --- Chaos behaviors (skip entirely when chaos hasn't started) ---
            respawn_window: WindowState | None = None
            if cc > 0.0:
                for ws in _windows_for_chaos_update(group_lists, current_group):
                    chaos_windows += 1
                    if _maybe_apply_drift(
                        ws,
                        chaos_clock=cc,
                        t_now=t_now,
                        update_interval=1.0 / 30.0,
                    ):
                        moved_windows += 1

                    # Message mutation trigger (countdown is in _render_window)
                    if (
                        ws.kind == "letter"
                        and ws.mutate_frames_remaining == 0
                        and random.random() < cc * 0.01
                    ):
                        ws.mutate_char(
                            chr(random.randint(33, 90)),
                            random.randint(15, 30),
                        )

                    # Noise respawning (at most 1 per frame to avoid stalls)
                    if (
                        respawn_window is None
                        and ws.kind == "noise"
                        and random.random() < cc * 0.005
                    ):
                        respawn_window = ws

            # Reuse the existing window/renderer — just mutate parameters
            if respawn_window is not None:
                ws = respawn_window
                old_cell = (ws.col, ws.row)
                _add_free_cell(free_noise_cells, free_noise_index, old_cell)
                ws.respawn(
                    seed=random.uniform(0.0, 100.0),
                    hue_offset=random.uniform(0.0, math.tau),
                    speed=random.uniform(0.5, 2.0),
                    position=_pick_noise_respawn_position(
                        free_noise_cells,
                        sx,
                        sy,
                        sw,
                        sh,
                        window=ws,
                    ),
                    drift_phase_x=random.uniform(0.0, math.tau),
                    drift_phase_y=random.uniform(0.0, math.tau),
                )
                _remove_free_cell(free_noise_cells, free_noise_index, (ws.col, ws.row))
                ws.drift_offset_x = 0
                ws.drift_offset_y = 0
                ws.drift_next_update_at = 0.0
                if ws.handle:
                    try:
                        glfw.set_window_pos(ws.handle.window, ws.x, ws.y)
                    except OSError as exc:
                        print(
                            f"Respawn position error ({ws.col},{ws.row}): {exc}",
                            file=sys.stderr,
                        )

            if profile:
                _t_chaos = _time.perf_counter()

            # --- Render ---
            base_tuple = scene.get_uniforms_tuple()

            # Iterate only the current render group + any flashing windows
            for ws in group_lists[current_group]:
                if ws.handle is None:
                    continue
                _try_render_window(ws, base_tuple, cc)

            # Render flashing windows from other groups (click feedback)
            for g in range(NUM_RENDER_GROUPS):
                if g == current_group:
                    continue
                for ws in group_lists[g]:
                    if ws.flash_remaining > 0 and ws.handle is not None:
                        flashing_renders += 1
                        _try_render_window(ws, base_tuple, 0.0, advance_state=False)

            # --- Clean up dead windows ---
            if any(ws.dead for ws in active):
                for ws in active:
                    if ws.dead and ws.win_addr in win_to_state:
                        del win_to_state[ws.win_addr]
                    if ws.dead and ws.kind == "noise":
                        _add_free_cell(
                            free_noise_cells, free_noise_index, (ws.col, ws.row)
                        )
                active = [ws for ws in active if not ws.dead]
                group_lists = [[ws for ws in gl if not ws.dead] for gl in group_lists]
                share_window = _refresh_share_window(active, share_window)

            # --- FPS / profile ---
            frame_number += 1
            fps_frame_count += 1
            if profile:
                elapsed_fps = now - fps_timer
                if elapsed_fps >= 2.0 and fps_frame_count > 0:
                    fps = fps_frame_count / elapsed_fps
                    print(
                        f"FPS: {fps:.1f}  frame: {1000.0 / fps:.1f}ms"
                        f"  windows: {len(active)}"
                    )
                    fps_frame_count = 0
                    fps_timer = now

            if profile:
                _t_render = _time.perf_counter()
                print(
                    f"  poll={(_t_poll - _t0) * 1000:.1f}ms"
                    f"  chaos={(_t_chaos - _t_poll) * 1000:.1f}ms"
                    f"  render={(_t_render - _t_chaos) * 1000:.1f}ms"
                    f"  chaos_windows={chaos_windows}"
                    f"  moved={moved_windows}"
                    f"  flash_renders={flashing_renders}"
                )
    finally:
        for ws in active:
            if ws.handle is not None:
                try:
                    glfw.make_context_current(ws.handle.window)
                    ws.handle.renderer.release()
                except (OSError, _mgl.Error) as exc:
                    print(f"Cleanup error (renderer): {exc}", file=sys.stderr)
                try:
                    glfw.destroy_window(ws.handle.window)
                except OSError as exc:
                    print(f"Cleanup error (window): {exc}", file=sys.stderr)
        try:
            glfw.terminate()
        except OSError as exc:
            print(f"Cleanup error (glfw.terminate): {exc}", file=sys.stderr)
