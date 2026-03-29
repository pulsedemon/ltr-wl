"""Tests for share-window reassignment logic in src.app."""

from __future__ import annotations

import importlib
import sys
from types import ModuleType
from typing import Any
from unittest.mock import MagicMock


def _load_app_module(monkeypatch):  # type: ignore[reportUnknownParameterType]
    fake_glfw = ModuleType("glfw")
    fake_moderngl = ModuleType("moderngl")
    fake_moderngl.Error = RuntimeError  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "glfw", fake_glfw)
    monkeypatch.setitem(sys.modules, "moderngl", fake_moderngl)

    sys.modules.pop("src.render", None)
    sys.modules.pop("src.app", None)

    return importlib.import_module("src.app")


def _make_ws(app_mod: Any, win: object) -> Any:
    ws: Any = app_mod._make_window_state("noise", 0, 0, 0, 0, 0.0)
    ws.handle = app_mod.WindowHandle(window=win, renderer=object())
    return ws


def test_refresh_share_window_keeps_live_anchor(
    monkeypatch,  # type: ignore[reportUnknownParameterType]
):
    app_mod = _load_app_module(monkeypatch)
    win = object()
    ws = _make_ws(app_mod, win)

    share = app_mod._refresh_share_window([ws], win)

    assert share is win


def test_refresh_share_window_reassigns_when_anchor_missing(
    monkeypatch,  # type: ignore[reportUnknownParameterType]
):
    app_mod = _load_app_module(monkeypatch)
    dead_anchor = object()
    live_win = object()
    ws = _make_ws(app_mod, live_win)

    share = app_mod._refresh_share_window([ws], dead_anchor)

    assert share is live_win


def test_refresh_share_window_returns_none_with_no_live_handles(
    monkeypatch,  # type: ignore[reportUnknownParameterType]
):
    app_mod = _load_app_module(monkeypatch)
    ws = app_mod._make_window_state("noise", 0, 0, 0, 0, 0.0)
    ws.handle = None

    share = app_mod._refresh_share_window([ws], object())

    assert share is None


def test_occupied_noise_cells_excludes_letters_and_dead_windows(
    monkeypatch,  # type: ignore[reportUnknownParameterType]
):
    app_mod = _load_app_module(monkeypatch)
    noise_live = _make_ws(app_mod, object())
    noise_live.col = 1
    noise_live.row = 2

    noise_dead = _make_ws(app_mod, object())
    noise_dead.col = 3
    noise_dead.row = 4
    noise_dead.dead = True

    letter = app_mod._make_window_state("letter", 0, 0, 5, 6, 0.0, char="A")
    letter.handle = app_mod.WindowHandle(window=object(), renderer=object())

    occupied = app_mod._occupied_noise_cells([noise_live, noise_dead, letter])

    assert occupied == {(1, 2)}


def test_pick_noise_respawn_position_avoids_other_noise_cells(
    monkeypatch,  # type: ignore[reportUnknownParameterType]
):
    app_mod = _load_app_module(monkeypatch)
    moving = _make_ws(app_mod, object())
    moving.col = 0
    moving.row = 0

    other = _make_ws(app_mod, object())
    other.col = 1
    other.row = 0

    expected = app_mod.layout.NoisePosition(0, 0, 0, 0)
    random_grid_position = MagicMock(return_value=expected)
    monkeypatch.setattr(app_mod.layout, "random_grid_position", random_grid_position)

    pos = app_mod._pick_noise_respawn_position(
        [moving, other],
        {(0, 1)},
        0,
        0,
        288,
        288,
        window=moving,
    )

    assert pos == expected
    random_grid_position.assert_called_once_with(
        0,
        0,
        288,
        288,
        occupied_cells={(1, 0), (0, 1)},
    )
