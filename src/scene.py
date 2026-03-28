"""NumPy-driven animation state for the procedural scene."""

from __future__ import annotations

import numpy as np

CHAOS_RAMP_SECONDS = 30.0


class Scene:
    def __init__(self) -> None:
        self.t = np.float64(0.0)
        self.seed = np.float32(np.random.uniform(0.0, 100.0))
        self.chaos = np.float32(0.0)
        self.chaos_clock = np.float32(0.0)
        self.hue = np.float32(0.0)

    def update(self, dt: float) -> None:
        self.t += dt
        t = float(self.t)
        self.chaos_clock = np.float32(min(1.0, (t / CHAOS_RAMP_SECONDS) ** 0.5))
        self.seed = np.float32(float(self.seed) + dt * 0.1)
        self.chaos = np.float32(
            0.15 + (0.5 + 0.5 * np.sin(t * 0.7)) * float(self.chaos_clock) * 0.85
        )
        self.hue = np.float32(
            (float(self.hue) + dt * (0.4 + float(self.chaos_clock) * 0.6))
            % (2.0 * np.pi)
        )

    def get_uniforms(self) -> dict[str, float]:
        return {
            "u_time": float(self.t),
            "u_seed": float(self.seed),
            "u_chaos": float(self.chaos),
            "u_chaos_clock": float(self.chaos_clock),
            "u_hue": float(self.hue),
        }

    def to_array(self) -> np.ndarray[tuple[int], np.dtype[np.float32]]:
        return np.array(
            [
                float(self.t),
                float(self.seed),
                float(self.chaos),
                float(self.hue),
                float(self.chaos_clock),
            ],
            dtype=np.float32,
        )

    def from_array(self, arr: np.ndarray[tuple[int], np.dtype[np.float32]]) -> None:
        self.t = np.float64(arr[0])
        self.seed = np.float32(arr[1])
        self.chaos = np.float32(arr[2])
        self.hue = np.float32(arr[3])
        if len(arr) > 4:
            self.chaos_clock = np.float32(arr[4])
