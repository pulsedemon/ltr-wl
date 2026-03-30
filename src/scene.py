"""Animation state for the procedural scene."""

from __future__ import annotations

import math
import random
from typing import NamedTuple

import numpy as np
import numpy.typing as npt

CHAOS_RAMP_SECONDS = 30.0  # chaos_clock reaches 1.0 here; sqrt ramp hits 50% at ~7.5s


class BaseUniforms(NamedTuple):
    """Base uniform values returned by Scene.get_uniforms_tuple()."""

    t: float
    seed: float
    chaos: float
    chaos_clock: float
    hue: float


class Scene:
    __slots__ = ("chaos", "chaos_clock", "hue", "seed", "t")

    def __init__(self) -> None:
        self.t: float = 0.0
        self.seed: float = random.uniform(0.0, 100.0)
        self.chaos: float = 0.0
        self.chaos_clock: float = 0.0
        self.hue: float = 0.0

    def update(self, dt: float) -> None:
        self.t += dt
        t = max(0.0, self.t)  # guard against negative t from clock quirks
        self.chaos_clock = min(1.0, (t / CHAOS_RAMP_SECONDS) ** 0.5)
        self.seed += dt * 0.1
        # 0.15 floor: SDF distortion even before chaos ramps; range [0.15, 1.0]
        self.chaos = 0.15 + (0.5 + 0.5 * math.sin(t * 0.7)) * self.chaos_clock * 0.85
        self.hue = (self.hue + dt * (0.4 + self.chaos_clock * 0.6)) % (math.tau)

    def get_uniforms(self) -> dict[str, float]:
        """Return base shader uniforms as a dict (no u_flash).

        For rendering, use get_uniforms_tuple() with _make_scene_values().
        """
        rot_angle = self.t * 0.5 + self.seed
        return {
            "u_time": self.t,
            "u_seed": self.seed,
            "u_chaos": self.chaos,
            "u_chaos_clock": self.chaos_clock,
            "u_hue": self.hue,
            "u_rot_cos": math.cos(rot_angle),
            "u_rot_sin": math.sin(rot_angle),
        }

    def get_uniforms_tuple(self) -> BaseUniforms:
        """Return base uniforms as a named tuple (no dict allocation)."""
        return BaseUniforms(
            t=self.t,
            seed=self.seed,
            chaos=self.chaos,
            chaos_clock=self.chaos_clock,
            hue=self.hue,
        )

    def to_array(self) -> npt.NDArray[np.float32]:
        return np.array(
            [self.t, self.seed, self.chaos, self.hue, self.chaos_clock],
            dtype=np.float32,
        )

    def from_array(self, arr: npt.NDArray[np.float32]) -> None:
        """Restore state from a preset array (4 or 5 elements).

        Validates finiteness. chaos and chaos_clock are both overwritten
        on the next update() call (re-derived from t each tick). They are
        loaded from the preset only to provide valid initial state before
        the first update. chaos_clock is clamped to [0.0, 1.0].
        """
        if len(arr) < 4:
            msg = f"Expected preset array of length >= 4, got {len(arr)}"
            raise ValueError(msg)
        values = [float(arr[i]) for i in range(min(len(arr), 5))]
        if not all(math.isfinite(v) for v in values):
            msg = "Preset contains non-finite values (NaN or inf)"
            raise ValueError(msg)
        self.t = values[0]
        self.seed = values[1]
        self.chaos = values[2]
        self.hue = values[3]
        if len(values) > 4:
            self.chaos_clock = max(0.0, min(1.0, values[4]))
        else:
            self.chaos_clock = 0.0
