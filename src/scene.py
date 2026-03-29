"""Animation state for the procedural scene."""

from __future__ import annotations

import math
import random

import numpy as np

CHAOS_RAMP_SECONDS = 30.0

_UNIFORM_KEYS = (
    "u_time",
    "u_seed",
    "u_chaos",
    "u_chaos_clock",
    "u_hue",
    "u_rot_cos",
    "u_rot_sin",
)


class Scene:
    def __init__(self) -> None:
        self.t: float = 0.0
        self.seed: float = random.uniform(0.0, 100.0)
        self.chaos: float = 0.0
        self.chaos_clock: float = 0.0
        self.hue: float = 0.0

    def update(self, dt: float) -> None:
        self.t += dt
        t = self.t
        self.chaos_clock = min(1.0, (t / CHAOS_RAMP_SECONDS) ** 0.5)
        self.seed += dt * 0.1
        # 0.15 floor: shapes always have organic wobble even before chaos ramps up
        self.chaos = 0.15 + (0.5 + 0.5 * math.sin(t * 0.7)) * self.chaos_clock * 0.85
        self.hue = (self.hue + dt * (0.4 + self.chaos_clock * 0.6)) % (2.0 * math.pi)

    def get_uniforms(self) -> dict[str, float]:
        return dict(zip(_UNIFORM_KEYS, self.get_uniforms_tuple(), strict=True))

    def get_uniforms_tuple(self) -> tuple[float, ...]:
        """Return base uniforms as a fixed-order tuple (no dict allocation).

        Order: (t, seed, chaos, chaos_clock, hue, rot_cos, rot_sin)
        """
        rot_angle = self.t * 0.5 + self.seed
        return (
            self.t,
            self.seed,
            self.chaos,
            self.chaos_clock,
            self.hue,
            math.cos(rot_angle),
            math.sin(rot_angle),
        )

    def to_array(self) -> np.ndarray[tuple[int], np.dtype[np.float32]]:
        return np.array(
            [self.t, self.seed, self.chaos, self.hue, self.chaos_clock],
            dtype=np.float32,
        )

    def from_array(self, arr: np.ndarray[tuple[int], np.dtype[np.float32]]) -> None:
        if len(arr) < 4:
            msg = f"Expected preset array of length >= 4, got {len(arr)}"
            raise ValueError(msg)
        self.t = float(arr[0])
        self.seed = float(arr[1])
        self.chaos = float(arr[2])
        self.hue = float(arr[3])
        if len(arr) > 4:
            self.chaos_clock = max(0.0, min(1.0, float(arr[4])))
        else:
            self.chaos_clock = 0.0
