"""Tests for the ltr_wl.__main__ entrypoint module."""

from __future__ import annotations

import importlib
import sys
from types import ModuleType
from unittest.mock import MagicMock

import pytest
import setproctitle


def test_import_has_no_side_effects(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_app = ModuleType("ltr_wl.app")
    fake_app.APP_NAME = "thisisnotavirus"  # type: ignore[attr-defined]
    fake_app.run = MagicMock()  # type: ignore[attr-defined]
    fake_io = ModuleType("ltr_wl.io_npy")
    fake_io.load_preset = MagicMock()  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "ltr_wl.app", fake_app)
    monkeypatch.setitem(sys.modules, "ltr_wl.io_npy", fake_io)
    sys.modules.pop("ltr_wl.__main__", None)

    importlib.import_module("ltr_wl.__main__")

    fake_app.run.assert_not_called()
    fake_io.load_preset.assert_not_called()


def test_main_invokes_run_with_parsed_args(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        ["npy", "HELLO", "--preset", "preset.npy", "--profile"],
    )
    sys.modules.pop("ltr_wl.__main__", None)

    main_mod = importlib.import_module("ltr_wl.__main__")
    load_preset = MagicMock(return_value="preset-state")
    run = MagicMock()
    monkeypatch.setattr(main_mod.io_npy, "load_preset", load_preset)
    monkeypatch.setattr(main_mod, "run", run)

    main_mod.main()

    load_preset.assert_called_once_with("preset.npy")
    run.assert_called_once_with("HELLO", "preset-state", profile=True)


def test_main_exits_on_preset_load_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "argv", ["npy", "HELLO", "--preset", "bad.npy"])
    sys.modules.pop("ltr_wl.__main__", None)

    main_mod = importlib.import_module("ltr_wl.__main__")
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
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "argv", ["npy", "HELLO"])
    sys.modules.pop("ltr_wl.__main__", None)

    main_mod = importlib.import_module("ltr_wl.__main__")
    run = MagicMock()
    monkeypatch.setattr(main_mod, "run", run)

    main_mod.main()

    run.assert_called_once_with("HELLO", None, profile=False)


def test_main_calls_setproctitle_with_app_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "argv", ["npy", "HELLO"])
    mock_setproctitle = MagicMock()
    monkeypatch.setattr(setproctitle, "setproctitle", mock_setproctitle)
    sys.modules.pop("ltr_wl.__main__", None)

    main_mod = importlib.import_module("ltr_wl.__main__")
    monkeypatch.setattr(main_mod, "run", MagicMock())

    main_mod.main()

    mock_setproctitle.assert_called_once_with("thisisnotavirus")


@pytest.mark.parametrize(
    "exc",
    [OSError("boom"), TypeError("bad type")],
    ids=["OSError", "TypeError"],
)
def test_main_continues_when_setproctitle_fails(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    exc: Exception,
) -> None:
    monkeypatch.setattr(sys, "argv", ["npy", "HELLO"])
    monkeypatch.setattr(setproctitle, "setproctitle", MagicMock(side_effect=exc))
    sys.modules.pop("ltr_wl.__main__", None)

    main_mod = importlib.import_module("ltr_wl.__main__")
    run = MagicMock()
    monkeypatch.setattr(main_mod, "run", run)

    main_mod.main()

    run.assert_called_once_with("HELLO", None, profile=False)
    assert "could not set process title" in capsys.readouterr().err
