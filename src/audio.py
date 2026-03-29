"""Synthesized audio tones mapped to grid positions."""

from __future__ import annotations

import sys

import numpy as np
import numpy.typing as npt

SAMPLE_RATE = 44100
DURATION = 0.18
BASE_FREQ = 130.81  # C3 -- low base so upper octaves stay in comfortable hearing range

_sd_import_warned: bool = False


def grid_to_freq(col: int, row: int, total_rows: int) -> float:
    """Map grid (col, row) to a frequency in Hz.

    Columns are chromatic semitones; rows are octaves.
    Row 0 (top) is the highest octave, row ``total_rows - 1`` (bottom)
    is the lowest.
    """
    octave = total_rows - 1 - row
    return BASE_FREQ * (2.0 ** (octave + col / 12.0))


def synthesize_tone(freq: float, chaos: float = 0.0) -> npt.NDArray[np.float32]:
    """Generate a short percussive tone as a float32 array.

    *chaos* (0-1) adds an upward frequency chirp (up to +50% at chaos=1).
    """
    n_samples = int(SAMPLE_RATE * DURATION)
    t = np.linspace(0.0, DURATION, n_samples, dtype=np.float32)

    # Chirp: frequency sweeps up with chaos
    chirp = 1.0 + chaos * 0.5 * (t / DURATION)
    phase = 2.0 * np.pi * freq * t * chirp

    # Fundamental + octave harmonic
    wave = np.sin(phase) + 0.3 * np.sin(phase * 2.0)

    # Envelope: 5 ms attack, exponential decay
    attack_samples = int(0.005 * SAMPLE_RATE)
    envelope = np.exp(-t * 15.0)
    envelope[:attack_samples] *= np.linspace(0.0, 1.0, attack_samples)

    wave *= envelope * 0.4
    return wave.astype(np.float32)


def play_tone(col: int, row: int, total_rows: int, chaos: float = 0.0) -> None:
    """Synthesize and play a tone for the given grid position."""
    global _sd_import_warned
    try:
        import sounddevice as sd  # type: ignore[import-untyped]
    except ImportError:
        if not _sd_import_warned:
            print(
                "play_tone: sounddevice not installed — "
                "run 'pip install sounddevice' to enable audio",
                file=sys.stderr,
            )
            _sd_import_warned = True
        return
    except OSError as exc:
        if not _sd_import_warned:
            print(
                f"play_tone: sounddevice failed to initialize ({exc}) — "
                "check PortAudio installation",
                file=sys.stderr,
            )
            _sd_import_warned = True
        return
    freq = grid_to_freq(col, row, total_rows)
    wave = synthesize_tone(freq, chaos)
    try:
        sd.play(wave, samplerate=SAMPLE_RATE)
    except (sd.PortAudioError, OSError) as exc:
        print(f"play_tone: audio device error: {exc}", file=sys.stderr)
