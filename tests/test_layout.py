"""Tests for src.layout — pure-math layout computation."""

from __future__ import annotations

from src.layout import (
    assign_spawn_times,
    compute_letter_positions,
    compute_noise_positions,
    grid_dimensions,
)

WIDTH = 128
HEIGHT = 128
GAP = 16
JITTER = 15


class TestComputeLetterPositions:
    def test_single_char(self):
        positions, occupied = compute_letter_positions(
            "A", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert len(positions) == 1
        char, x, y, col, row = positions[0]
        assert char == "A"
        assert abs(x - (1920 // 2 - WIDTH // 2)) <= 15
        assert abs(y - (1080 // 2 - HEIGHT // 2)) <= 15
        assert col == 0
        assert row == 0
        assert len(occupied) == 1

    def test_spaces_are_skipped_in_output(self):
        positions, _occupied = compute_letter_positions(
            "A B", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        chars = [c for c, _, _, _, _ in positions]
        assert chars == ["A", "B"]

    def test_spaces_create_gaps_in_positions(self):
        positions, _occupied = compute_letter_positions(
            "A B", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert positions[1][1] > positions[0][1]

    def test_wraps_to_multiple_rows(self):
        positions, _occupied = compute_letter_positions(
            "ABCD", screen_x=0, screen_y=0, screen_w=400, screen_h=800
        )
        assert len(positions) == 4
        assert positions[0][2] < positions[2][2]

    def test_respects_screen_offset(self):
        positions, _occupied = compute_letter_positions(
            "A", screen_x=100, screen_y=50, screen_w=1920, screen_h=1080
        )
        _, x, y, _, _ = positions[0]
        assert x >= 100
        assert y >= 50

    def test_occupied_cells_match_positions(self):
        positions, occupied = compute_letter_positions(
            "AB", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert len(occupied) == len(positions)


class TestComputeNoisePositions:
    def test_fills_remaining_grid_cells(self):
        _positions, occupied = compute_letter_positions(
            "AB", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        noise = compute_noise_positions(
            occupied, screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        tile = WIDTH + GAP
        total_cells = (1920 // tile) * (1080 // tile)
        assert len(noise) == total_cells - len(occupied)

    def test_no_letters_fills_entire_grid(self):
        noise = compute_noise_positions(
            set(), screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        tile = WIDTH + GAP
        total_cells = (1920 // tile) * (1080 // tile)
        assert len(noise) == total_cells

    def test_positions_near_screen_bounds(self):
        noise = compute_noise_positions(
            set(), screen_x=100, screen_y=50, screen_w=800, screen_h=600
        )
        for x, y, _col, _row in noise:
            assert x >= 100 - JITTER
            assert y >= 50 - JITTER


class TestGridDimensions:
    def test_standard_screen(self):
        cols, rows = grid_dimensions(1920, 1080)
        tile = WIDTH + GAP
        assert cols == 1920 // tile
        assert rows == 1080 // tile

    def test_minimum_one(self):
        cols, rows = grid_dimensions(10, 10)
        assert cols == 1
        assert rows == 1


class TestAssignSpawnTimes:
    def test_correct_counts(self):
        noise_times, letter_times = assign_spawn_times(noise_count=10, letter_count=5)
        assert len(noise_times) == 10
        assert len(letter_times) == 5

    def test_noise_spans_0_to_5(self):
        noise_times, _ = assign_spawn_times(noise_count=50, letter_count=5)
        assert min(noise_times) >= 0.0
        assert max(noise_times) <= 5.0

    def test_noise_times_sorted(self):
        noise_times, _ = assign_spawn_times(noise_count=50, letter_count=5)
        assert noise_times == sorted(noise_times)

    def test_letter_times_are_ordered(self):
        _, letter_times = assign_spawn_times(noise_count=10, letter_count=5)
        assert letter_times == sorted(letter_times)

    def test_letter_spans_0_3_to_0_6(self):
        _, letter_times = assign_spawn_times(noise_count=10, letter_count=5)
        assert min(letter_times) >= 0.3
        assert max(letter_times) <= 0.6

    def test_zero_letters(self):
        noise_times, letter_times = assign_spawn_times(noise_count=5, letter_count=0)
        assert len(noise_times) == 5
        assert letter_times == []

    def test_single_letter(self):
        noise_times, letter_times = assign_spawn_times(noise_count=5, letter_count=1)
        assert len(noise_times) == 5
        assert letter_times == [0.3]
