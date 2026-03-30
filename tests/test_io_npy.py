"""Tests for ltr_wl.io_npy — file I/O with .npy format."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest

from ltr_wl.io_npy import dump_framebuffer, load_preset, save_preset


class TestPresetRoundTrip:
    def test_save_and_load(self, tmp_path: Path):
        path = tmp_path / "test_preset.npy"
        state = np.array([1.0, 2.0, 3.0, 4.0], dtype=np.float32)
        save_preset(path, state)
        loaded = load_preset(path)
        np.testing.assert_array_equal(loaded, state)

    def test_preserves_dtype(self, tmp_path: Path):
        path = tmp_path / "test_preset.npy"
        state = np.array([0.5, 1.5, 2.5, 3.5], dtype=np.float32)
        save_preset(path, state)
        loaded = load_preset(path)
        assert loaded.dtype == np.float32

    def test_accepts_string_path(self, tmp_path: Path):
        path = str(tmp_path / "test_preset.npy")
        state = np.array([1.0, 2.0, 3.0, 4.0], dtype=np.float32)
        save_preset(path, state)
        loaded = load_preset(path)
        np.testing.assert_array_equal(loaded, state)

    def test_load_rejects_multidimensional(self, tmp_path: Path):
        path = tmp_path / "bad.npy"
        np.save(path, np.zeros((2, 3), dtype=np.float32))
        with pytest.raises(ValueError, match="1-D"):
            load_preset(path)

    def test_load_casts_to_float32(self, tmp_path: Path):
        path = tmp_path / "f64.npy"
        np.save(path, np.array([1.0, 2.0, 3.0, 4.0], dtype=np.float64))
        loaded = load_preset(path)
        assert loaded.dtype == np.float32

    def test_load_nonexistent_raises(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError):
            load_preset(tmp_path / "nonexistent.npy")

    def test_load_rejects_short_array(self, tmp_path: Path):
        path = tmp_path / "short.npy"
        np.save(path, np.array([1.0, 2.0], dtype=np.float32))
        with pytest.raises(ValueError, match="too short"):
            load_preset(path)

    def test_load_warns_on_long_array(self, tmp_path: Path):
        path = tmp_path / "long.npy"
        np.save(path, np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], dtype=np.float32))
        with pytest.warns(UserWarning, match="extra values ignored"):
            result = load_preset(path)
        assert len(result) == 5

    def test_load_rejects_npz_file(self, tmp_path: Path):
        npz_path = tmp_path / "bad.npz"
        np.savez(npz_path, data=np.array([1.0, 2.0]))
        # Rename to .npy so load_preset reads it via np.load
        npy_path = tmp_path / "bad.npy"
        npz_path.rename(npy_path)
        with pytest.raises(TypeError, match="Expected ndarray"):
            load_preset(npy_path)


class TestDumpFramebuffer:
    def test_writes_flipped_framebuffer(
        self, tmp_path: Path, mock_moderngl_ctx: MagicMock
    ) -> None:
        path = tmp_path / "frame.npy"
        dump_framebuffer(mock_moderngl_ctx, path, width=2, height=2)

        pixels = np.load(path)
        assert pixels.shape == (2, 2, 3)
        # OpenGL bottom row (blue, white) should become top row after flip
        np.testing.assert_array_equal(pixels[0, 0], [0, 0, 255])
        np.testing.assert_array_equal(pixels[0, 1], [255, 255, 255])
        # OpenGL top row (red, green) should become bottom row after flip
        np.testing.assert_array_equal(pixels[1, 0], [255, 0, 0])
        np.testing.assert_array_equal(pixels[1, 1], [0, 255, 0])

    def test_calls_fbo_read_with_3_components(
        self, tmp_path: Path, mock_moderngl_ctx: MagicMock
    ) -> None:
        dump_framebuffer(mock_moderngl_ctx, tmp_path / "frame.npy", width=2, height=2)
        mock_moderngl_ctx.fbo.read.assert_called_once_with(components=3)
