"""Save/load presets and framebuffer dumps as .npy files."""

from __future__ import annotations

from pathlib import Path

import moderngl
import numpy as np


def save_preset(
    path: str | Path, state_array: np.ndarray[tuple[int], np.dtype[np.float32]]
) -> None:
    np.save(path, state_array)


def load_preset(
    path: str | Path,
) -> np.ndarray[tuple[int], np.dtype[np.float32]]:
    return np.load(path)  # type: ignore[return-value]


def dump_framebuffer(
    ctx: moderngl.Context,
    path: str | Path,
    width: int = 128,
    height: int = 128,
) -> None:
    raw = ctx.fbo.read(components=3)
    pixels: np.ndarray[tuple[int, int, int], np.dtype[np.uint8]] = np.frombuffer(
        raw, dtype=np.uint8
    ).reshape((height, width, 3))
    # OpenGL reads bottom-to-top; flip vertically
    pixels = pixels[::-1].copy()
    np.save(path, pixels)
