"""Tests for ltr_wl.scene — pure NumPy logic, no GPU needed."""

from __future__ import annotations

import math

import numpy as np
import pytest

from ltr_wl.scene import BaseUniforms, Scene


class TestSceneInit:
    def test_initial_time_is_zero(self):
        scene = Scene()
        assert float(scene.t) == 0.0

    def test_initial_seed_in_range(self):
        scene = Scene()
        assert 0.0 <= float(scene.seed) <= 100.0

    def test_initial_chaos(self):
        scene = Scene()
        assert float(scene.chaos) == 0.0

    def test_initial_chaos_clock(self):
        scene = Scene()
        assert float(scene.chaos_clock) == 0.0

    def test_initial_hue(self):
        scene = Scene()
        assert float(scene.hue) == 0.0


class TestSceneUpdate:
    def test_time_advances(self):
        scene = Scene()
        scene.update(1.0)
        assert float(scene.t) == pytest.approx(1.0)

    def test_seed_increases(self):
        scene = Scene()
        seed_before = float(scene.seed)
        scene.update(1.0)
        assert float(scene.seed) > seed_before

    def test_chaos_stays_bounded(self):
        scene = Scene()
        for _ in range(100):
            scene.update(0.1)
        assert 0.0 <= float(scene.chaos) <= 1.0

    def test_chaos_clock_ramps(self):
        scene = Scene()
        # At t=0, chaos_clock = 0
        assert float(scene.chaos_clock) == pytest.approx(0.0)
        # Advance to t=15 → (15/30)^0.5 ≈ 0.7071
        scene.update(15.0)
        assert float(scene.chaos_clock) == pytest.approx(0.7071, abs=1e-3)

    def test_chaos_clock_reaches_one(self):
        scene = Scene()
        scene.update(30.0)
        assert float(scene.chaos_clock) == pytest.approx(1.0)

    def test_chaos_clock_clamps(self):
        scene = Scene()
        scene.update(60.0)
        assert float(scene.chaos_clock) == pytest.approx(1.0)

    def test_chaos_modulated_by_clock(self):
        scene = Scene()
        # At t=0, chaos should be 0 since chaos_clock is 0
        assert float(scene.chaos) == pytest.approx(0.0)
        # After significant time, chaos should be nonzero
        scene.update(30.0)
        assert float(scene.chaos) > 0.0

    def test_chaos_has_floor_after_update(self):
        scene = Scene()
        scene.update(0.001)
        assert float(scene.chaos) >= 0.15

    def test_hue_wraps_around(self):
        scene = Scene()
        # Advance enough for hue to wrap
        for _ in range(500):
            scene.update(0.1)
        assert 0.0 <= float(scene.hue) < math.tau


class TestSceneUniforms:
    def test_returns_expected_keys(self):
        scene = Scene()
        uniforms = scene.get_uniforms()
        assert set(uniforms.keys()) == {
            "u_time",
            "u_seed",
            "u_chaos",
            "u_chaos_clock",
            "u_hue",
            "u_rot_cos",
            "u_rot_sin",
        }

    def test_values_are_floats(self):
        scene = Scene()
        for value in scene.get_uniforms().values():
            assert isinstance(value, float)

    def test_uniforms_reflect_state(self):
        scene = Scene()
        scene.update(2.5)
        uniforms = scene.get_uniforms()
        assert uniforms["u_time"] == pytest.approx(2.5)


class TestSceneUniformsTuple:
    def test_returns_base_uniforms(self):
        scene = Scene()
        scene.update(1.0)
        t = scene.get_uniforms_tuple()
        assert isinstance(t, BaseUniforms)

    def test_tuple_length_matches_fields(self):
        scene = Scene()
        scene.update(1.0)
        t = scene.get_uniforms_tuple()
        assert len(t) == len(BaseUniforms._fields)

    def test_named_access(self):
        scene = Scene()
        scene.update(2.5)
        t = scene.get_uniforms_tuple()
        assert t.t == pytest.approx(2.5)
        assert t.chaos >= 0.0
        assert t.hue >= 0.0

    def test_tuple_values_match_dict(self):
        scene = Scene()
        scene.update(2.5)
        d = scene.get_uniforms()
        t = scene.get_uniforms_tuple()
        field_to_key = {
            "t": "u_time",
            "seed": "u_seed",
            "chaos": "u_chaos",
            "chaos_clock": "u_chaos_clock",
            "hue": "u_hue",
        }
        for field, key in field_to_key.items():
            assert getattr(t, field) == pytest.approx(d[key]), f"Mismatch for {field}"

    def test_tuple_values_are_floats(self):
        scene = Scene()
        for v in scene.get_uniforms_tuple():
            assert isinstance(v, float)


class TestSceneSerialization:
    def test_round_trip(self):
        scene = Scene()
        scene.update(3.7)

        arr = scene.to_array()
        assert arr.dtype == np.float32
        assert arr.shape == (5,)

        restored = Scene()
        restored.from_array(arr)
        assert restored.get_uniforms() == pytest.approx(scene.get_uniforms(), abs=1e-5)

    def test_to_array_preserves_values(self):
        scene = Scene()
        scene.update(1.0)
        arr = scene.to_array()
        assert float(arr[0]) == pytest.approx(float(scene.t), abs=1e-5)
        assert float(arr[1]) == pytest.approx(float(scene.seed), abs=1e-5)
        assert float(arr[2]) == pytest.approx(float(scene.chaos), abs=1e-5)
        assert float(arr[3]) == pytest.approx(float(scene.hue), abs=1e-5)
        assert float(arr[4]) == pytest.approx(float(scene.chaos_clock), abs=1e-5)

    def test_from_array_backwards_compatible(self):
        """Old 4-element presets should still load."""
        scene = Scene()
        old_arr = np.array([5.0, 1.5, 0.8, 3.14], dtype=np.float32)
        scene.from_array(old_arr)
        assert float(scene.t) == pytest.approx(5.0, abs=1e-5)
        assert float(scene.chaos_clock) == pytest.approx(0.0)

    def test_from_array_rejects_short_array(self):
        scene = Scene()
        with pytest.raises(ValueError, match="length >= 4"):
            scene.from_array(np.array([1.0, 2.0], dtype=np.float32))

    def test_from_array_4elem_resets_chaos_clock(self):
        """Loading a 4-element preset after a 5-element one resets chaos_clock."""
        scene = Scene()
        scene.from_array(np.array([1.0, 2.0, 0.5, 1.0, 0.8], dtype=np.float32))
        assert scene.chaos_clock == pytest.approx(0.8)
        scene.from_array(np.array([5.0, 1.5, 0.8, 3.14], dtype=np.float32))
        assert scene.chaos_clock == 0.0

    def test_from_array_clamps_chaos_clock(self):
        scene = Scene()
        arr = np.array([1.0, 2.0, 0.5, 1.0, 5.0], dtype=np.float32)
        scene.from_array(arr)
        assert scene.chaos_clock == 1.0

        arr2 = np.array([1.0, 2.0, 0.5, 1.0, -1.0], dtype=np.float32)
        scene.from_array(arr2)
        assert scene.chaos_clock == 0.0

    def test_from_array_rejects_nan(self):
        scene = Scene()
        arr = np.array([1.0, float("nan"), 0.5, 1.0], dtype=np.float32)
        with pytest.raises(ValueError, match="non-finite"):
            scene.from_array(arr)

    def test_from_array_rejects_inf(self):
        scene = Scene()
        arr = np.array([1.0, 2.0, float("inf"), 1.0], dtype=np.float32)
        with pytest.raises(ValueError, match="non-finite"):
            scene.from_array(arr)

    def test_from_array_ignores_extra_elements(self):
        scene = Scene()
        arr = np.array([1.0, 2.0, 0.5, 1.0, 0.8, 99.0], dtype=np.float32)
        scene.from_array(arr)
        assert scene.t == pytest.approx(1.0)
        assert scene.seed == pytest.approx(2.0)
        assert scene.chaos == pytest.approx(0.5)
        assert scene.hue == pytest.approx(1.0)
        assert scene.chaos_clock == pytest.approx(0.8)


class TestSceneEdgeCases:
    def test_negative_dt_clamps_chaos_clock(self):
        """Negative dt making t negative doesn't crash — chaos_clock stays safe."""
        scene = Scene()
        scene.update(-1.0)
        assert scene.t == -1.0  # raw t goes negative
        assert scene.chaos_clock >= 0.0  # guarded by max(0.0, t)
