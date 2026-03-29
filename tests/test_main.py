"""Tests for the src.__main__ entrypoint module."""

from __future__ import annotations

import importlib
import sys
from types import ModuleType
from unittest.mock import MagicMock

import pytest


def test_import_has_no_side_effects(monkeypatch):  # type: ignore[reportUnknownParameterType]
    fake_app = ModuleType("src.app")
    fake_app.run = MagicMock()
    fake_io = ModuleType("src.io_npy")
    fake_io.load_preset = MagicMock()

    monkeypatch.setitem(sys.modules, "src.app", fake_app)
    monkeypatch.setitem(sys.modules, "src.io_npy", fake_io)
    sys.modules.pop("src.__main__", None)

    importlib.import_module("src.__main__")

    fake_app.run.assert_not_called()
    fake_io.load_preset.assert_not_called()


def test_main_invokes_run_with_parsed_args(
    monkeypatch,  # type: ignore[reportUnknownParameterType]
):
    monkeypatch.setattr(
        sys,
        "argv",
        ["npy", "HELLO", "--preset", "preset.npy", "--profile"],
    )
    sys.modules.pop("src.__main__", None)

    main_mod = importlib.import_module("src.__main__")
    load_preset = MagicMock(return_value="preset-state")
    run = MagicMock()
    monkeypatch.setattr(main_mod.io_npy, "load_preset", load_preset)
    monkeypatch.setattr(main_mod, "run", run)

    main_mod.main()

    load_preset.assert_called_once_with("preset.npy")
    run.assert_called_once_with("HELLO", "preset-state", profile=True)


def test_main_exits_on_preset_load_failure(
    monkeypatch,  # type: ignore[reportUnknownParameterType]
):
    monkeypatch.setattr(sys, "argv", ["npy", "HELLO", "--preset", "bad.npy"])
    sys.modules.pop("src.__main__", None)

    main_mod = importlib.import_module("src.__main__")
    monkeypatch.setattr(
        main_mod.io_npy,
        "load_preset",
        MagicMock(side_effect=FileNotFoundError("not found")),
    )
    run_mock = MagicMock()
    monkeypatch.setattr(main_mod, "run", run_mock)

    with pytest.raises(SystemExit) as exc_info:
        main_mod.main()

    assert exc_info.value.code == 2
    run_mock.assert_not_called()


def test_main_without_preset_passes_none(
    monkeypatch,  # type: ignore[reportUnknownParameterType]
):
    monkeypatch.setattr(sys, "argv", ["npy", "HELLO"])
    sys.modules.pop("src.__main__", None)

    main_mod = importlib.import_module("src.__main__")
    run = MagicMock()
    monkeypatch.setattr(main_mod, "run", run)

    main_mod.main()

    run.assert_called_once_with("HELLO", None, profile=False)
