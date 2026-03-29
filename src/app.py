"""GLFW window creation, staggered spawning, per-window rendering."""

from __future__ import annotations

import ctypes
import math
import random
import time as _time
from collections import deque
from dataclasses import dataclass
from typing import Literal

import glfw
import moderngl as _mgl
import numpy as np

from . import audio, io_npy, layout, macos_always_on_top
from .render import Renderer
from .scene import Scene

WIDTH = 128
HEIGHT = 128
FLASH_FRAMES = 8
NUM_RENDER_GROUPS = 4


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
    glitch_frames_remaining: int = 0
    glitch_mode: Literal["black", "static", "freeze", ""] = ""
    col: int = 0
    row: int = 0
    render_group: int = 0
    mutate_frames_remaining: int = 0
    flash_remaining: int = 0
    window: object | None = None
    renderer: Renderer | None = None


def _make_scene_values(base: tuple[float, ...], ws: WindowState) -> tuple[float, ...]:
    """Build scene uniform tuple from base tuple + per-window offsets.

    Base order: (t, seed, chaos, chaos_clock, hue, rot_cos, rot_sin)
    Output order: (t, seed, chaos, chaos_clock, hue, rot_cos, rot_sin, flash)
    """
    t = base[0] * ws.speed
    rot_angle = t * 0.5 + ws.seed
    hue = (base[4] + ws.hue_offset) % (2.0 * math.pi)
    flash = ws.flash_remaining / FLASH_FRAMES if ws.flash_remaining > 0 else 0.0
    return (
        t,
        ws.seed,
        base[2],
        base[3],
        hue,
        math.cos(rot_angle),
        math.sin(rot_angle),
        flash,
    )


def _make_glyph_values(base: tuple[float, ...], ws: WindowState) -> tuple[float, ...]:
    """Build glyph uniform tuple from base tuple + per-window offsets.

    Base order: (t, seed, chaos, chaos_clock, hue, rot_cos, rot_sin)
    Output order: (t, seed, chaos_clock, hue, char, flash)
    """
    t = base[0] * ws.speed
    hue = (base[4] + ws.hue_offset) % (2.0 * math.pi)
    flash = ws.flash_remaining / FLASH_FRAMES if ws.flash_remaining > 0 else 0.0
    return (t, ws.seed, base[3], hue, float(ord(ws.char)), flash)


def _win_addr(win: object) -> int:
    """Return the stable native pointer address of a GLFW window handle."""
    return ctypes.cast(win, ctypes.c_void_p).value  # type: ignore[arg-type]


def _render_window(ws: WindowState, base_tuple: tuple[float, ...], cc: float) -> None:
    """Render a single window: context switch, draw, swap."""
    assert ws.window is not None
    assert ws.renderer is not None
    glfw.make_context_current(ws.window)

    # Glitch-out handling
    if ws.glitch_frames_remaining > 0:
        ws.glitch_frames_remaining -= 1
        if ws.glitch_mode == "black":
            ws.renderer.ctx.clear(0.0, 0.0, 0.0)
        elif ws.glitch_mode == "static":
            g = random.random() * 0.5
            ws.renderer.ctx.clear(g, g, g)
        # "freeze" = skip draw, keep last frame
        glfw.swap_buffers(ws.window)
        if ws.flash_remaining > 0:
            ws.flash_remaining -= 1
        return

    if cc > 0.0 and random.random() < cc * 0.02:
        ws.glitch_frames_remaining = random.randint(5, 15)
        ws.glitch_mode = random.choice(["black", "static", "freeze"])

    if ws.kind == "letter":
        values = _make_glyph_values(base_tuple, ws)
    else:
        values = _make_scene_values(base_tuple, ws)
    ws.renderer.draw_fast(values)
    glfw.swap_buffers(ws.window)

    if ws.flash_remaining > 0:
        ws.flash_remaining -= 1


def _spawn_window(ws: WindowState, share: object | None = None) -> bool:
    """Create a GLFW window + renderer for the given WindowState.

    If *share* is provided, the new window shares the GL context's object
    namespace (programs, buffers) with the share window, making context
    switches between them cheaper.
    """
    win = glfw.create_window(WIDTH, HEIGHT, "npy", None, share)
    if not win:
        return False
    glfw.set_window_pos(win, ws.x, ws.y)
    glfw.make_context_current(win)
    glfw.swap_interval(0)

    _mgl._store.default_context = None  # type: ignore[attr-defined]

    frag = "glyph.frag" if ws.kind == "letter" else "scene.frag"
    try:
        ws.renderer = Renderer(WIDTH, HEIGHT, frag=frag)
    except Exception:
        glfw.destroy_window(win)
        return False
    ws.window = win
    return True


def run(
    text: str,
    initial_state: np.ndarray[tuple[int], np.dtype[np.float32]] | None = None,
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
    sx, sy, sw, sh = glfw.get_monitor_workarea(monitor)

    # --- Compute layout ---
    letter_positions, occupied_cells = layout.compute_letter_positions(
        text, sx, sy, sw, sh
    )
    noise_positions = layout.compute_noise_positions(occupied_cells, sx, sy, sw, sh)
    noise_times, letter_times = layout.assign_spawn_times(
        len(noise_positions), len(letter_positions)
    )
    _total_cols, total_rows = layout.grid_dimensions(sw, sh)

    # --- Build WindowState list ---
    pending_list: list[WindowState] = []

    for i, (x, y, nc, nr) in enumerate(noise_positions):
        pending_list.append(
            WindowState(
                kind="noise",
                x=x,
                y=y,
                char="",
                original_char="",
                seed=random.uniform(0.0, 100.0),
                hue_offset=random.uniform(0.0, 2.0 * math.pi),
                speed=random.uniform(0.5, 2.0),
                spawn_time=noise_times[i],
                col=nc,
                row=nr,
                drift_phase_x=random.uniform(0.0, 2.0 * math.pi),
                drift_phase_y=random.uniform(0.0, 2.0 * math.pi),
            )
        )

    for i, (ch, x, y, lc, lr) in enumerate(letter_positions):
        pending_list.append(
            WindowState(
                kind="letter",
                x=x,
                y=y,
                char=ch,
                original_char=ch,
                seed=random.uniform(0.0, 100.0),
                hue_offset=random.uniform(0.0, 2.0 * math.pi),
                speed=1.0,
                spawn_time=letter_times[i],
                col=lc,
                row=lr,
                drift_phase_x=random.uniform(0.0, 2.0 * math.pi),
                drift_phase_y=random.uniform(0.0, 2.0 * math.pi),
            )
        )

    # Sort by spawn time, then convert to deque for O(1) popleft
    pending_list.sort(key=lambda ws: ws.spawn_time)
    pending: deque[WindowState] = deque(pending_list)

    active: list[WindowState] = []
    group_lists: list[list[WindowState]] = [[] for _ in range(NUM_RENDER_GROUPS)]
    share_window: object | None = None  # first window; others share its GL context

    scene = Scene()
    if initial_state is not None:
        scene.from_array(initial_state)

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
                print(f"Failed to save preset: {exc}")
        elif key == glfw.KEY_F and active:
            ws0 = active[0]
            if ws0.window and ws0.renderer:
                try:
                    glfw.make_context_current(ws0.window)
                    io_npy.dump_framebuffer(
                        ws0.renderer.ctx, "frame.npy", WIDTH, HEIGHT
                    )
                except OSError as exc:
                    print(f"Failed to dump frame: {exc}")

    def on_mouse_button(win: object, button: int, action: int, _mods: int) -> None:
        if button != glfw.MOUSE_BUTTON_LEFT or action != glfw.PRESS:
            return
        ws = win_to_state.get(_win_addr(win))
        if ws is None:
            return
        ws.flash_remaining = FLASH_FRAMES
        audio.play_tone(ws.col, ws.row, total_rows, chaos=scene.chaos_clock)

    # --- main loop ---
    start_time = glfw.get_time()
    last_time = start_time
    on_top_set = False
    frame_number = 0
    fps_frame_count = 0
    fps_timer = start_time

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
                    if share_window is None:
                        share_window = ws.window
                    glfw.set_key_callback(ws.window, on_key)
                    glfw.set_mouse_button_callback(ws.window, on_mouse_button)
                    win_to_state[_win_addr(ws.window)] = ws
                    ws.render_group = len(active) % NUM_RENDER_GROUPS
                    active.append(ws)
                    group_lists[ws.render_group].append(ws)

            # Elevate all windows after spawning completes
            if not on_top_set and not pending:
                if active and active[0].window:
                    macos_always_on_top.ensure_on_top(active[0].window)
                on_top_set = True

            if frame_number % 30 == 0 and any(
                glfw.window_should_close(ws.window) for ws in active if ws.window
            ):
                break

            scene.update(dt)
            cc = float(scene.chaos_clock)
            t_now = float(scene.t)

            # --- Chaos behaviors (skip entirely when chaos hasn't started) ---
            respawn_list: list[int] = []
            if cc > 0.0:
                for idx, ws in enumerate(active):
                    if not ws.window or not ws.renderer:
                        continue

                    # Window drift (skip when amplitude < 1 pixel)
                    amp = cc * 8.0 * (0.5 if ws.kind == "letter" else 1.0)
                    if amp >= 1.0:
                        dx = amp * math.sin(t_now * 1.3 + ws.drift_phase_x)
                        dy = amp * math.cos(t_now * 0.9 + ws.drift_phase_y)
                        glfw.set_window_pos(ws.window, ws.x + int(dx), ws.y + int(dy))

                    # Message mutation (letter windows only)
                    if ws.kind == "letter":
                        if ws.mutate_frames_remaining > 0:
                            ws.mutate_frames_remaining -= 1
                            if ws.mutate_frames_remaining == 0:
                                ws.char = ws.original_char
                        elif random.random() < cc * 0.01:
                            ws.char = chr(random.randint(33, 90))
                            ws.mutate_frames_remaining = random.randint(15, 30)

                    # Noise respawning
                    if ws.kind == "noise" and random.random() < cc * 0.005:
                        respawn_list.append(idx)

            # Process at most 1 noise respawn per frame to avoid stalls
            # Reuse the existing window/renderer — just mutate parameters
            if respawn_list:
                idx = respawn_list[0]
                ws = active[idx]
                ws.seed = random.uniform(0.0, 100.0)
                ws.hue_offset = random.uniform(0.0, 2.0 * math.pi)
                ws.speed = random.uniform(0.5, 2.0)
                # Grid-aligned position with jitter (matches initial layout)
                tile = layout.WIDTH + layout.GAP
                n_cols = max(1, sw // tile)
                n_rows = max(1, sh // tile)
                grid_w = n_cols * tile - layout.GAP
                grid_h = n_rows * tile - layout.GAP
                origin_x = sx + (sw - grid_w) // 2
                origin_y = sy + (sh - grid_h) // 2
                col = random.randint(0, n_cols - 1)
                row = random.randint(0, n_rows - 1)
                jit = layout.JITTER
                ws.x = origin_x + col * tile + random.randint(-jit, jit)
                ws.y = origin_y + row * tile + random.randint(-jit, jit)
                ws.col = col
                ws.row = row
                ws.drift_phase_x = random.uniform(0.0, 2.0 * math.pi)
                ws.drift_phase_y = random.uniform(0.0, 2.0 * math.pi)
                ws.glitch_frames_remaining = 0
                ws.glitch_mode = ""
                if ws.window:
                    glfw.set_window_pos(ws.window, ws.x, ws.y)

            if profile:
                _t_chaos = _time.perf_counter()

            # --- Render ---
            base_tuple = scene.get_uniforms_tuple()
            current_group = frame_number % NUM_RENDER_GROUPS

            # Iterate only the current render group + any flashing windows
            for ws in group_lists[current_group]:
                if not ws.window or not ws.renderer:
                    continue
                _render_window(ws, base_tuple, cc)

            # Render flashing windows from other groups (click feedback)
            for g in range(NUM_RENDER_GROUPS):
                if g == current_group:
                    continue
                for ws in group_lists[g]:
                    if ws.flash_remaining > 0 and ws.window and ws.renderer:
                        _render_window(ws, base_tuple, cc)

            # --- FPS / profile ---
            frame_number += 1
            fps_frame_count += 1
            if now - fps_timer >= 2.0:
                fps = fps_frame_count / (now - fps_timer)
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
                )
    finally:
        for ws in active:
            if ws.window and ws.renderer:
                try:
                    glfw.make_context_current(ws.window)
                    ws.renderer.release()
                    glfw.destroy_window(ws.window)
                except Exception:
                    pass
        glfw.terminate()
