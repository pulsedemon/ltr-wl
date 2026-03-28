"""Save/load presets and framebuffer dumps as .npy files."""

from pathlib import Path

import numpy as np


def save_preset(path: str | Path, state_array: np.ndarray) -> None:
    np.save(path, state_array)


def load_preset(path: str | Path) -> np.ndarray:
    return np.load(path)


def dump_framebuffer(ctx, path: str | Path, width: int = 128, height: int = 128) -> None:
    raw = ctx.fbo.read(components=3)
    pixels = np.frombuffer(raw, dtype=np.uint8).reshape((height, width, 3))
    # OpenGL reads bottom-to-top; flip vertically
    pixels = pixels[::-1].copy()
    np.save(path, pixels)
