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
    flat = np.frombuffer(raw, dtype=np.uint8)
    pixels = flat.reshape((height, width, 3))  # type: ignore[reportUnknownMemberType]
    # OpenGL reads bottom-to-top; flip vertically
    flipped: np.ndarray[tuple[int, int, int], np.dtype[np.uint8]] = pixels[::-1].copy()  # type: ignore[reportUnknownMemberType]
    np.save(path, flipped)
