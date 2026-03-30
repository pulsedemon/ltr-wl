from __future__ import annotations

from ltr_wl import macos_always_on_top


def test_fallback_enabled_defaults_off(monkeypatch) -> None:
    monkeypatch.delenv("NPY_MACOS_ALWAYS_ON_TOP_FALLBACK", raising=False)

    assert macos_always_on_top.fallback_enabled() is False


def test_fallback_enabled_accepts_truthy_values(monkeypatch) -> None:
    monkeypatch.setenv("NPY_MACOS_ALWAYS_ON_TOP_FALLBACK", "TrUe")

    assert macos_always_on_top.fallback_enabled() is True


def test_ensure_on_top_skips_when_fallback_disabled(monkeypatch) -> None:
    monkeypatch.setattr(macos_always_on_top.sys, "platform", "darwin")
    monkeypatch.delenv("NPY_MACOS_ALWAYS_ON_TOP_FALLBACK", raising=False)

    assert macos_always_on_top.ensure_on_top(object()) is False
