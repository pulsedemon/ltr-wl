"""Save/load presets and framebuffer dumps as .npy files."""

from __future__ import annotations

import warnings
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
    data = np.load(path, allow_pickle=False)
    if not isinstance(data, np.ndarray):
        msg = f"Expected ndarray in preset file, got {type(data).__name__}"
        raise TypeError(msg)
    if data.ndim != 1:
        msg = f"Expected 1-D preset array, got {data.ndim}-D"
        raise ValueError(msg)
    arr = data.astype(np.float32, copy=False)
    if len(arr) < 4:
        msg = f"Preset array too short: expected >= 4 elements, got {len(arr)}"
        raise ValueError(msg)
    if len(arr) > 5:
        warnings.warn(
            f"Preset array has {len(arr)} elements (expected 4 or 5);"
            " extra values ignored",
            stacklevel=2,
        )
    return arr  # type: ignore[return-value]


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
