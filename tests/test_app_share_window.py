"""Tests for share-window reassignment logic in src.app."""

from __future__ import annotations

import importlib
import sys
from types import ModuleType
from typing import Any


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
