"""Tests for the audio synthesis module."""

from __future__ import annotations

import sys
from types import ModuleType
from unittest.mock import MagicMock, patch

import numpy as np

# Ensure a mock sounddevice module exists so tests work without PortAudio
if "sounddevice" not in sys.modules:
    _mock_sd = ModuleType("sounddevice")
    _mock_sd.play = MagicMock()  # type: ignore[attr-defined]
    _mock_sd.PortAudioError = type("PortAudioError", (Exception,), {})  # type: ignore[attr-defined]
    sys.modules["sounddevice"] = _mock_sd

from ltr_wl.audio import (
    BASE_FREQ,
    DURATION,
    SAMPLE_RATE,
    grid_to_freq,
    play_tone,
    synthesize_tone,
)


class TestGridToFreq:
    def test_bottom_left_is_base_freq(self):
        total_rows = 5
        freq = grid_to_freq(0, total_rows - 1, total_rows)
        assert freq == BASE_FREQ

    def test_twelve_semitones_is_octave(self):
        total_rows = 5
        f0 = grid_to_freq(0, 0, total_rows)
        f12 = grid_to_freq(12, 0, total_rows)
        assert abs(f12 / f0 - 2.0) < 1e-6

    def test_row_shift_is_octave(self):
        total_rows = 5
        f_bottom = grid_to_freq(0, total_rows - 1, total_rows)
        f_above = grid_to_freq(0, total_rows - 2, total_rows)
        assert abs(f_above / f_bottom - 2.0) < 1e-6

    def test_top_row_highest_pitch(self):
        total_rows = 5
        f_top = grid_to_freq(0, 0, total_rows)
        f_bottom = grid_to_freq(0, total_rows - 1, total_rows)
        assert f_top > f_bottom

    def test_higher_col_higher_freq(self):
        freq_a = grid_to_freq(3, 2, 5)
        freq_b = grid_to_freq(5, 2, 5)
        assert freq_b > freq_a


class TestSynthesizeTone:
    def test_output_shape(self):
        wave = synthesize_tone(440.0)
        expected_samples = int(SAMPLE_RATE * DURATION)
        assert wave.shape == (expected_samples,)

    def test_output_dtype(self):
        wave = synthesize_tone(440.0)
        assert wave.dtype == np.float32

    def test_values_in_range(self):
        wave = synthesize_tone(440.0)
        assert np.all(wave >= -1.0)
        assert np.all(wave <= 1.0)

    def test_envelope_decays(self):
        wave = synthesize_tone(440.0)
        # First 10% of samples (after attack) should have larger amplitude
        # than last 10%
        n = len(wave)
        early = np.abs(wave[n // 10 : n // 5]).mean()
        late = np.abs(wave[-n // 10 :]).mean()
        assert early > late

    def test_chaos_changes_waveform(self):
        wave_clean = synthesize_tone(440.0, chaos=0.0)
        wave_dirty = synthesize_tone(440.0, chaos=1.0)
        assert not np.array_equal(wave_clean, wave_dirty)


class TestPlayTone:
    @patch("sounddevice.play")
    def test_calls_sounddevice_play(self, mock_play):  # type: ignore[reportUnknownParameterType]
        play_tone(5, 3, 8, chaos=0.2)
        mock_play.assert_called_once()  # type: ignore[reportUnknownMemberType]
        call_args = mock_play.call_args  # type: ignore[reportUnknownVariableType]
        assert isinstance(call_args[0][0], np.ndarray)
        assert call_args[1]["samplerate"] == SAMPLE_RATE

    @patch(
        "sounddevice.play",
        side_effect=sys.modules["sounddevice"].PortAudioError("no device"),  # type: ignore[union-attr]
    )
    def test_play_tone_handles_playback_error(self, _mock_play):  # type: ignore[reportUnknownParameterType]
        # Should not raise even if sd.play fails with PortAudioError
        play_tone(0, 0, 1)


class TestPlayToneImportError:
    def test_warns_once_when_sounddevice_missing(  # type: ignore[reportUnknownParameterType]
        self,
        capsys,  # type: ignore[reportUnknownParameterType]
    ) -> None:
        import ltr_wl.audio as audio_mod

        # Save original state
        orig_warned = audio_mod._sd_import_warned  # type: ignore[reportPrivateUsage]
        try:
            audio_mod._sd_import_warned = False  # type: ignore[reportPrivateUsage]
            # Temporarily make sounddevice import fail
            with patch.dict(sys.modules, {"sounddevice": None}):
                play_tone(0, 0, 1)
                captured = capsys.readouterr()  # type: ignore[reportUnknownMemberType]
                assert "sounddevice not installed" in captured.err  # type: ignore[reportUnknownMemberType]

                # Second call should NOT warn again
                play_tone(0, 0, 1)
                captured2 = capsys.readouterr()  # type: ignore[reportUnknownMemberType]
                assert "sounddevice not installed" not in captured2.err  # type: ignore[reportUnknownMemberType]
        finally:
            audio_mod._sd_import_warned = orig_warned  # type: ignore[reportPrivateUsage]
