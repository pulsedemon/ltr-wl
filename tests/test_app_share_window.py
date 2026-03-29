"""Tests for share-window reassignment logic in src.app."""

from __future__ import annotations

import importlib
import math
import sys
from types import ModuleType
from typing import Any
from unittest.mock import MagicMock

import pytest


def _load_app_module(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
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
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_mod = _load_app_module(monkeypatch)
    win = object()
    ws = _make_ws(app_mod, win)

    share = app_mod._refresh_share_window([ws], win)

    assert share is win


def test_refresh_share_window_reassigns_when_anchor_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_mod = _load_app_module(monkeypatch)
    dead_anchor = object()
    live_win = object()
    ws = _make_ws(app_mod, live_win)

    share = app_mod._refresh_share_window([ws], dead_anchor)

    assert share is live_win


def test_refresh_share_window_returns_none_with_no_live_handles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_mod = _load_app_module(monkeypatch)
    ws = app_mod._make_window_state("noise", 0, 0, 0, 0, 0.0)
    ws.handle = None

    share = app_mod._refresh_share_window([ws], object())

    assert share is None


def test_occupied_noise_cells_excludes_letters_and_dead_windows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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


def test_pick_noise_respawn_position_uses_cached_free_cells(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_mod = _load_app_module(monkeypatch)
    moving = _make_ws(app_mod, object())
    moving.col = 2
    moving.row = 1

    expected = app_mod.layout.GridPosition(0, 0, 0, 0)
    position_for_cell = MagicMock(return_value=expected)
    monkeypatch.setattr(app_mod, "_grid_position_for_cell", position_for_cell)
    choice = MagicMock(return_value=(1, 0))
    monkeypatch.setattr(app_mod.random, "choice", choice)

    pos = app_mod._pick_noise_respawn_position(
        [(0, 1), (1, 0)],
        0,
        0,
        288,
        288,
        window=moving,
    )

    assert pos == expected
    choice.assert_called_once_with([(0, 1), (1, 0), (2, 1)])
    position_for_cell.assert_called_once_with(0, 0, 288, 288, (1, 0))


def test_windows_for_chaos_update_includes_current_group_and_flashing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_mod = _load_app_module(monkeypatch)
    current = _make_ws(app_mod, object())
    flashing = _make_ws(app_mod, object())
    flashing.flash_remaining = 3
    idle = _make_ws(app_mod, object())
    no_handle = app_mod._make_window_state("noise", 0, 0, 0, 0, 0.0)

    result = app_mod._windows_for_chaos_update(
        [[current, no_handle], [flashing], [idle], []],
        0,
    )

    assert result == [current, flashing]


def test_maybe_apply_drift_skips_unchanged_integer_position(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_mod = _load_app_module(monkeypatch)
    set_window_pos = MagicMock()
    monkeypatch.setattr(app_mod.glfw, "set_window_pos", set_window_pos, raising=False)

    ws = _make_ws(app_mod, object())
    ws.drift_offset_x = 2
    ws.drift_offset_y = 1
    ws.drift_next_update_at = 0.0
    ws.drift_phase_x = 0.0
    ws.drift_phase_y = 0.0
    monkeypatch.setattr(app_mod.math, "sin", lambda _value: 1.0)
    monkeypatch.setattr(app_mod.math, "cos", lambda _value: 0.5)

    moved = app_mod._maybe_apply_drift(
        ws,
        chaos_clock=0.3,
        t_now=0.0,
        update_interval=1.0 / 30.0,
    )

    assert moved is False
    set_window_pos.assert_not_called()


# --- GlitchState tests ---


def test_glitch_state_rejects_zero_frames(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)
    with pytest.raises(ValueError, match="positive"):
        app_mod.GlitchState(frames_remaining=0, mode="black")


def test_glitch_state_rejects_negative_frames(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)
    with pytest.raises(ValueError, match="positive"):
        app_mod.GlitchState(frames_remaining=-5, mode="static")


def test_glitch_state_tick_countdown(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)
    g = app_mod.GlitchState(frames_remaining=3, mode="freeze")
    assert g.tick() is True  # 3 -> 2
    assert g.tick() is True  # 2 -> 1
    assert g.tick() is False  # 1 -> 0
    assert g.frames_remaining == 0


# --- WindowState tests ---


def test_window_state_letter_requires_single_char(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_mod = _load_app_module(monkeypatch)
    with pytest.raises(ValueError, match="single char"):
        app_mod._make_window_state("letter", 0, 0, 0, 0, 0.0, char="")


def test_window_state_noise_rejects_nonempty_char(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_mod = _load_app_module(monkeypatch)
    with pytest.raises(ValueError, match="empty char"):
        app_mod.WindowState(
            kind="noise",
            x=0,
            y=0,
            char="X",
            original_char="X",
            seed=1.0,
            hue_offset=0.0,
            speed=1.0,
            spawn_time=0.0,
        )


def test_window_state_respawn_updates_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_mod = _load_app_module(monkeypatch)
    ws = app_mod._make_window_state("noise", 0, 0, 0, 0, 0.0)
    ws.glitch = app_mod.GlitchState(frames_remaining=5, mode="black")
    original_kind = ws.kind
    original_handle = ws.handle

    ws.respawn(
        seed=99.0,
        hue_offset=1.5,
        speed=2.0,
        position=(10, 20, 3, 4),
        drift_phase_x=0.1,
        drift_phase_y=0.2,
    )

    assert ws.seed == 99.0
    assert ws.hue_offset == 1.5
    assert ws.speed == 2.0
    assert ws.x == 10
    assert ws.y == 20
    assert ws.col == 3
    assert ws.row == 4
    assert ws.drift_phase_x == 0.1
    assert ws.drift_phase_y == 0.2
    assert ws.glitch is None
    # Preserved fields
    assert ws.kind == original_kind
    assert ws.handle == original_handle


# --- _make_scene_values / _make_glyph_values tests ---


def test_make_scene_values_time_scaling(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)
    base = app_mod.BaseUniforms(t=10.0, seed=1.0, chaos=0.5, chaos_clock=0.5, hue=0.0)
    ws = app_mod._make_window_state("noise", 0, 0, 0, 0, 0.0)
    ws.speed = 2.0

    vals = app_mod._make_scene_values(base, ws)
    assert vals.u_time == pytest.approx(20.0)


def test_make_scene_values_hue_wrapping(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)
    base = app_mod.BaseUniforms(t=1.0, seed=1.0, chaos=0.5, chaos_clock=0.5, hue=5.0)
    ws = app_mod._make_window_state("noise", 0, 0, 0, 0, 0.0)
    ws.hue_offset = 3.0

    vals = app_mod._make_scene_values(base, ws)
    assert vals.u_hue == pytest.approx((5.0 + 3.0) % math.tau)


def test_make_scene_values_flash_normalization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_mod = _load_app_module(monkeypatch)

    base = app_mod.BaseUniforms(t=1.0, seed=1.0, chaos=0.5, chaos_clock=0.5, hue=0.0)
    ws = app_mod._make_window_state("noise", 0, 0, 0, 0, 0.0)

    # No flash
    ws.flash_remaining = 0
    vals = app_mod._make_scene_values(base, ws)
    assert vals.u_flash == 0.0

    # Active flash
    ws.flash_remaining = 4
    vals = app_mod._make_scene_values(base, ws)
    assert vals.u_flash == pytest.approx(4.0 / app_mod.FLASH_FRAMES)


def test_make_glyph_values_char_ordinal(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)

    base = app_mod.BaseUniforms(t=1.0, seed=1.0, chaos=0.5, chaos_clock=0.5, hue=0.0)
    ws = app_mod._make_window_state("letter", 0, 0, 0, 0, 0.0, char="Z")

    vals = app_mod._make_glyph_values(base, ws)
    assert vals.u_char == float(ord("Z"))


def test_make_glyph_values_time_scaling(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)
    base = app_mod.BaseUniforms(t=10.0, seed=1.0, chaos=0.5, chaos_clock=0.5, hue=0.0)
    ws = app_mod._make_window_state("letter", 0, 0, 0, 0, 0.0, char="A")
    ws.speed = 2.0

    vals = app_mod._make_glyph_values(base, ws)
    assert vals.u_time == pytest.approx(20.0)


def test_make_glyph_values_hue_wrapping(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)
    base = app_mod.BaseUniforms(t=1.0, seed=1.0, chaos=0.5, chaos_clock=0.5, hue=5.0)
    ws = app_mod._make_window_state("letter", 0, 0, 0, 0, 0.0, char="A")
    ws.hue_offset = 3.0

    vals = app_mod._make_glyph_values(base, ws)
    assert vals.u_hue == pytest.approx((5.0 + 3.0) % math.tau)


# --- _win_addr tests ---


def test_win_addr_returns_int(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)
    import ctypes

    win = ctypes.c_void_p(12345)
    assert app_mod._win_addr(win) == 12345


def test_win_addr_rejects_null(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)
    import ctypes

    with pytest.raises(ValueError, match="null"):
        app_mod._win_addr(ctypes.c_void_p(None))


# --- mutate_char tests ---


def test_mutate_char_on_letter(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)
    ws = app_mod._make_window_state("letter", 0, 0, 0, 0, 0.0, char="A")

    ws.mutate_char("Z", 10)
    assert ws.char == "Z"
    assert ws.mutate_frames_remaining == 10


def test_mutate_char_rejects_noise(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)
    ws = app_mod._make_window_state("noise", 0, 0, 0, 0, 0.0)

    with pytest.raises(ValueError, match="only letter"):
        ws.mutate_char("X", 5)


def test_mutate_char_rejects_multi_char(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)
    ws = app_mod._make_window_state("letter", 0, 0, 0, 0, 0.0, char="A")

    with pytest.raises(ValueError, match="single character"):
        ws.mutate_char("AB", 5)


def test_respawn_rejects_letter(monkeypatch: pytest.MonkeyPatch) -> None:
    app_mod = _load_app_module(monkeypatch)
    ws = app_mod._make_window_state("letter", 0, 0, 0, 0, 0.0, char="A")

    with pytest.raises(ValueError, match="only valid for noise"):
        ws.respawn(
            seed=1.0,
            hue_offset=0.0,
            speed=1.0,
            position=(0, 0, 0, 0),
            drift_phase_x=0.0,
            drift_phase_y=0.0,
        )
