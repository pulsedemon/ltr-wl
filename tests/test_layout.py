"""Tests for src.layout — pure-math layout computation."""

from __future__ import annotations

from src.layout import (
    assign_spawn_times,
    compute_letter_positions,
    compute_noise_positions,
)

WIDTH = 128
HEIGHT = 128
GAP = 16


class TestComputeLetterPositions:
    def test_single_char(self):
        positions = compute_letter_positions(
            "A", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert len(positions) == 1
        char, x, y = positions[0]
        assert char == "A"
        assert abs(x - (1920 // 2 - WIDTH // 2)) <= 15
        assert abs(y - (1080 // 2 - HEIGHT // 2)) <= 15

    def test_spaces_are_skipped_in_output(self):
        positions = compute_letter_positions(
            "A B", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        chars = [c for c, _, _ in positions]
        assert chars == ["A", "B"]

    def test_spaces_create_gaps_in_positions(self):
        positions = compute_letter_positions(
            "A B", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert positions[1][1] > positions[0][1]

    def test_wraps_to_multiple_rows(self):
        positions = compute_letter_positions(
            "ABCD", screen_x=0, screen_y=0, screen_w=400, screen_h=800
        )
        assert len(positions) == 4
        assert positions[0][2] < positions[2][2]

    def test_respects_screen_offset(self):
        positions = compute_letter_positions(
            "A", screen_x=100, screen_y=50, screen_w=1920, screen_h=1080
        )
        _, x, y = positions[0]
        assert x >= 100
        assert y >= 50


class TestComputeNoisePositions:
    def test_count_is_2x_letters_minimum_10(self):
        positions = compute_noise_positions(
            letter_count=3, screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert len(positions) == 10

    def test_count_scales_with_letters(self):
        positions = compute_noise_positions(
            letter_count=20, screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert len(positions) == 40

    def test_positions_within_screen(self):
        positions = compute_noise_positions(
            letter_count=5, screen_x=100, screen_y=50, screen_w=800, screen_h=600
        )
        for x, y in positions:
            assert 100 <= x <= 100 + 800 - 128
            assert 50 <= y <= 50 + 600 - 128


class TestAssignSpawnTimes:
    def test_noise_before_letters(self):
        noise_times, letter_times = assign_spawn_times(noise_count=10, letter_count=5)
        assert len(noise_times) == 10
        assert len(letter_times) == 5
        assert max(noise_times) <= max(letter_times)

    def test_noise_spans_0_to_0_4(self):
        noise_times, _ = assign_spawn_times(noise_count=10, letter_count=5)
        assert min(noise_times) >= 0.0
        assert max(noise_times) <= 0.4

    def test_letter_times_are_ordered(self):
        _, letter_times = assign_spawn_times(noise_count=10, letter_count=5)
        assert letter_times == sorted(letter_times)

    def test_letter_spans_0_3_to_0_6(self):
        _, letter_times = assign_spawn_times(noise_count=10, letter_count=5)
        assert min(letter_times) >= 0.3
        assert max(letter_times) <= 0.6
