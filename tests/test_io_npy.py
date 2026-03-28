"""Tests for src.io_npy — file I/O with .npy format."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from src.io_npy import dump_framebuffer, load_preset, save_preset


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


class TestDumpFramebuffer:
    def test_writes_flipped_framebuffer(self, tmp_path: Path, mock_moderngl_ctx):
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

    def test_calls_fbo_read_with_3_components(self, tmp_path: Path, mock_moderngl_ctx):
        dump_framebuffer(mock_moderngl_ctx, tmp_path / "frame.npy", width=2, height=2)
        mock_moderngl_ctx.fbo.read.assert_called_once_with(components=3)
