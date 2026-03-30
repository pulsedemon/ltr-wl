"""Shared fixtures for tests. Mocks GPU-dependent modules."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest


@pytest.fixture()
def mock_moderngl_ctx() -> MagicMock:
    """A fake moderngl.Context for testing dump_framebuffer."""
    ctx = MagicMock()
    # 2x2 RGB framebuffer (bottom-to-top: row0=[red,green], row1=[blue,white])
    ctx.fbo.read.return_value = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 255])
    return ctx
