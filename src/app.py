"""GLFW window creation, staggered spawning, per-window rendering."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import glfw
import moderngl as _mgl
import numpy as np

from . import io_npy, layout, macos_always_on_top
from .render import Renderer
from .scene import Scene

WIDTH = 128
HEIGHT = 128


@dataclass
class WindowState:
    """Per-window metadata for rendering and spawning."""

    kind: str  # "letter" or "noise"
    x: int
    y: int
    char: str  # the character (letter windows only, "" for noise)
    seed: float
    hue_offset: float
    speed: float  # time multiplier (noise: 0.5-2.0, letter: 1.0)
    spawn_time: float
    window: object | None = None
    renderer: Renderer | None = None


def _make_uniforms(scene: Scene, ws: WindowState) -> dict[str, float]:
    """Build per-window uniforms from global scene state + window offsets."""
    base = scene.get_uniforms()
    base["u_seed"] = ws.seed
    base["u_hue"] = (base["u_hue"] + ws.hue_offset) % (2.0 * math.pi)
    base["u_time"] = base["u_time"] * ws.speed
    if ws.kind == "letter":
        base["u_char"] = float(ord(ws.char))
    return base


def _spawn_window(ws: WindowState) -> bool:
    """Create a GLFW window + renderer for the given WindowState."""
    win = glfw.create_window(WIDTH, HEIGHT, "npy", None, None)
    if not win:
        return False
    glfw.set_window_pos(win, ws.x, ws.y)
    glfw.make_context_current(win)
    glfw.swap_interval(0)

    _mgl._store.default_context = None  # type: ignore[attr-defined]

    frag = "glyph.frag" if ws.kind == "letter" else "scene.frag"
    ws.renderer = Renderer(WIDTH, HEIGHT, frag=frag)
    ws.window = win
    return True


def run(
    text: str,
    initial_state: np.ndarray[tuple[int], np.dtype[np.float32]] | None = None,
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
    letter_positions = layout.compute_letter_positions(text, sx, sy, sw, sh)
    noise_positions = layout.compute_noise_positions(
        len(letter_positions), sx, sy, sw, sh
    )
    noise_times, letter_times = layout.assign_spawn_times(
        len(noise_positions), len(letter_positions)
    )

    # --- Build WindowState list ---
    pending: list[WindowState] = []

    for i, (x, y) in enumerate(noise_positions):
        pending.append(
            WindowState(
                kind="noise",
                x=x,
                y=y,
                char="",
                seed=random.uniform(0.0, 100.0),
                hue_offset=random.uniform(0.0, 2.0 * math.pi),
                speed=random.uniform(0.5, 2.0),
                spawn_time=noise_times[i],
            )
        )

    for i, (ch, x, y) in enumerate(letter_positions):
        pending.append(
            WindowState(
                kind="letter",
                x=x,
                y=y,
                char=ch,
                seed=random.uniform(0.0, 100.0),
                hue_offset=random.uniform(0.0, 2.0 * math.pi),
                speed=1.0,
                spawn_time=letter_times[i],
            )
        )

    # Sort by spawn time
    pending.sort(key=lambda ws: ws.spawn_time)

    active: list[WindowState] = []

    scene = Scene()
    if initial_state is not None:
        scene.from_array(initial_state)

    # --- key callback ---
    should_quit = False

    def on_key(_win: object, key: int, _scancode: int, action: int, _mods: int) -> None:
        nonlocal should_quit
        if action != glfw.PRESS:
            return
        if key in (glfw.KEY_ESCAPE, glfw.KEY_Q):
            should_quit = True
        elif key == glfw.KEY_S:
            io_npy.save_preset("preset.npy", scene.to_array())
        elif key == glfw.KEY_F and active:
            ws0 = active[0]
            if ws0.window and ws0.renderer:
                glfw.make_context_current(ws0.window)
                io_npy.dump_framebuffer(ws0.renderer.ctx, "frame.npy", WIDTH, HEIGHT)

    # --- main loop ---
    start_time = glfw.get_time()
    last_time = start_time
    on_top_set = False

    while not should_quit:
        glfw.poll_events()

        now = glfw.get_time()
        dt = now - last_time
        last_time = now
        elapsed = now - start_time

        # Spawn pending windows
        while pending and pending[0].spawn_time <= elapsed:
            ws = pending.pop(0)
            if _spawn_window(ws):
                glfw.set_key_callback(ws.window, on_key)
                active.append(ws)

                if not on_top_set:
                    macos_always_on_top.ensure_on_top(ws.window)
                    on_top_set = True

        if any(glfw.window_should_close(ws.window) for ws in active if ws.window):
            break

        scene.update(dt)

        for ws in active:
            if ws.window and ws.renderer:
                glfw.make_context_current(ws.window)
                uniforms = _make_uniforms(scene, ws)
                ws.renderer.draw(uniforms)
                glfw.swap_buffers(ws.window)

    # Cleanup
    for ws in active:
        if ws.window and ws.renderer:
            glfw.make_context_current(ws.window)
            ws.renderer.release()
            glfw.destroy_window(ws.window)
    glfw.terminate()
