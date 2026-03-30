"""Tests for ltr_wl.layout — pure-math layout computation."""

from __future__ import annotations

import random

import pytest

from ltr_wl.layout import (
    GAP,
    HEIGHT,
    JITTER,
    TILE,
    WIDTH,
    GridOrigin,
    assign_spawn_times,
    compute_letter_positions,
    compute_noise_positions,
    grid_dimensions,
    random_grid_position,
)


class TestComputeLetterPositions:
    def test_single_char(self):
        random.seed(42)
        positions, occupied = compute_letter_positions(
            "A", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert len(positions) == 1
        char, x, y, col, row = positions[0]
        assert char == "A"
        assert abs(x - (1920 // 2 - WIDTH // 2)) <= JITTER
        assert abs(y - (1080 // 2 - HEIGHT // 2)) <= JITTER
        # col/row should be screen-grid center, not (0, 0)
        total_cols = 1920 // TILE
        total_rows = 1080 // TILE
        assert col == total_cols // 2
        assert row == total_rows // 2
        assert len(occupied) == 1
        assert (col, row) in occupied

    def test_spaces_are_skipped_in_output(self):
        random.seed(42)
        positions, _occupied = compute_letter_positions(
            "A B", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        chars = [c for c, _, _, _, _ in positions]
        assert chars == ["A", "B"]

    def test_spaces_create_gaps_in_positions(self):
        random.seed(42)
        positions, _occupied = compute_letter_positions(
            "A B", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert positions[1][1] > positions[0][1]

    def test_wraps_to_multiple_rows(self):
        random.seed(42)
        positions, _occupied = compute_letter_positions(
            "ABCD", screen_x=0, screen_y=0, screen_w=400, screen_h=800
        )
        assert len(positions) == 4
        assert positions[0].row < positions[2].row

    def test_respects_screen_offset(self):
        random.seed(42)
        positions, _occupied = compute_letter_positions(
            "A", screen_x=100, screen_y=50, screen_w=1920, screen_h=1080
        )
        _, x, y, _, _ = positions[0]
        assert x >= 100
        assert y >= 50

    def test_occupied_cells_match_positions(self):
        random.seed(42)
        positions, occupied = compute_letter_positions(
            "AB", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert len(occupied) == len(positions)
        # occupied cells should use the same col/row as the position tuples
        for _, _, _, col, row in positions:
            assert (col, row) in occupied

    def test_occupied_cells_are_screen_grid_coordinates(self):
        random.seed(42)
        positions, occupied = compute_letter_positions(
            "A", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        # A single centered char should NOT be at (0, 0)
        assert (0, 0) not in occupied
        _, _, _, col, row = positions[0]
        # Should be near center of the screen grid
        assert col > 0
        assert row > 0

    def test_empty_string(self):
        positions, occupied = compute_letter_positions(
            "", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert positions == []
        assert occupied == set()

    def test_all_spaces_returns_empty(self):
        positions, occupied = compute_letter_positions(
            "   ", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert positions == []
        assert occupied == set()


class TestComputeNoisePositions:
    def test_fills_remaining_grid_cells(self):
        random.seed(42)
        _positions, occupied = compute_letter_positions(
            "AB", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        noise = compute_noise_positions(
            occupied, screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        total_cells = (1920 // TILE) * (1080 // TILE)
        assert len(noise) == total_cells - len(occupied)

    def test_noise_excludes_letter_positions(self):
        """Noise windows must not overlap letter screen-grid cells."""
        random.seed(42)
        positions, occupied = compute_letter_positions(
            "HI", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        noise = compute_noise_positions(
            occupied, screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        letter_cells = {(col, row) for _, _, _, col, row in positions}
        noise_cells = {(col, row) for _, _, col, row in noise}
        assert letter_cells & noise_cells == set()

    def test_no_letters_fills_entire_grid(self):
        random.seed(42)
        noise = compute_noise_positions(
            set(), screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        total_cells = (1920 // TILE) * (1080 // TILE)
        assert len(noise) == total_cells

    def test_positions_near_screen_bounds(self):
        random.seed(42)
        noise = compute_noise_positions(
            set(), screen_x=100, screen_y=50, screen_w=800, screen_h=600
        )
        for x, y, _col, _row in noise:
            assert x >= 100 - JITTER
            assert y >= 50 - JITTER

    def test_noise_cells_are_unique(self):
        random.seed(42)
        noise = compute_noise_positions(
            set(), screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        cells = [(n.col, n.row) for n in noise]
        assert len(cells) == len(set(cells))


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
        random.seed(42)
        noise_times, _ = assign_spawn_times(noise_count=50, letter_count=5)
        assert min(noise_times) >= 0.0
        assert max(noise_times) <= 5.0

    def test_noise_times_sorted(self):
        random.seed(42)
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

    def test_zero_noise(self):
        noise_times, letter_times = assign_spawn_times(noise_count=0, letter_count=3)
        assert noise_times == []
        assert len(letter_times) == 3


class TestRandomGridPosition:
    def test_returns_within_screen(self):
        random.seed(42)
        for _ in range(50):
            x, y, col, row = random_grid_position(0, 0, 1920, 1080)
            assert x >= -JITTER
            assert y >= -JITTER
            assert col >= 0
            assert row >= 0
            assert col < 1920 // TILE
            assert row < 1080 // TILE

    def test_respects_screen_offset(self):
        random.seed(42)
        for _ in range(50):
            x, y, _col, _row = random_grid_position(100, 50, 800, 600)
            assert x >= 100 - JITTER
            assert y >= 50 - JITTER

    def test_avoids_occupied_cells(self):
        random.seed(42)
        occupied = {(0, 0), (1, 0), (0, 1)}
        for _ in range(100):
            _, _, col, row = random_grid_position(
                0, 0, 1920, 1080, occupied_cells=occupied
            )
            assert (col, row) not in occupied

    def test_falls_back_when_all_occupied(self):
        random.seed(42)
        # With a tiny screen (1 cell), all cells are occupied
        cols, rows = 1, 1
        occupied = {(c, r) for c in range(cols) for r in range(rows)}
        # Should still return a position without raising
        result = random_grid_position(0, 0, TILE, TILE, occupied_cells=occupied)
        assert len(result) == 4

    def test_empty_set_treated_as_no_occupied(self):
        """Empty set is falsy, same as None — all cells are available."""
        random.seed(42)
        for _ in range(50):
            _x, _y, col, row = random_grid_position(
                0, 0, 1920, 1080, occupied_cells=set()
            )
            assert col >= 0
            assert row >= 0

    def test_never_returns_occupied_cell_when_free_cells_exist(self):
        cols, rows = grid_dimensions(1920, 1080)
        free_cell = (cols - 1, rows - 1)
        occupied = {
            (c, r) for c in range(cols) for r in range(rows) if (c, r) != free_cell
        }
        random.seed(12345)
        for _ in range(300):
            _x, _y, col, row = random_grid_position(
                0, 0, 1920, 1080, occupied_cells=occupied
            )
            assert (col, row) == free_cell


class TestLongTextOverflow:
    def test_long_text_is_capped_to_visible_grid(self):
        random.seed(42)
        text = "A" * 100
        positions, _occupied = compute_letter_positions(
            text, screen_x=0, screen_y=0, screen_w=400, screen_h=400
        )
        cols, rows = grid_dimensions(400, 400)
        assert len(positions) == cols * rows
        rows_used = {p.row for p in positions}
        assert len(rows_used) > 1

    def test_long_text_positions_stay_in_bounds(self):
        random.seed(42)
        text = "ABCDEFGHIJ" * 20  # 200 chars on a small screen
        positions, occupied = compute_letter_positions(
            text, screen_x=0, screen_y=0, screen_w=400, screen_h=400
        )
        cols, rows = grid_dimensions(400, 400)
        assert len(positions) == cols * rows
        assert len(occupied) == cols * rows
        for _, _, _, col, row in positions:
            assert 0 <= col < cols
            assert 0 <= row < rows
        for col, row in occupied:
            assert 0 <= col < cols
            assert 0 <= row < rows


class TestGridOriginValidation:
    def test_valid_construction(self):
        g = GridOrigin(0, 0, 10, 10)
        assert g.cols == 10
        assert g.rows == 10

    def test_rejects_zero_cols(self):
        with pytest.raises(ValueError, match="cols and rows must be >= 1"):
            GridOrigin(0, 0, 0, 5)

    def test_rejects_zero_rows(self):
        with pytest.raises(ValueError, match="cols and rows must be >= 1"):
            GridOrigin(0, 0, 5, 0)

    def test_rejects_negative(self):
        with pytest.raises(ValueError, match="cols and rows must be >= 1"):
            GridOrigin(0, 0, -1, -1)


class TestComputeLetterPositionsUppercase:
    def test_lowercase_converted_to_uppercase(self):
        random.seed(42)
        positions, _occupied = compute_letter_positions(
            "abc", screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert [p.char for p in positions] == ["A", "B", "C"]


class TestAssignSpawnTimesTwoLetters:
    def test_two_letters_span_0_3_to_0_6(self):
        _, letter_times = assign_spawn_times(noise_count=0, letter_count=2)
        assert letter_times == [pytest.approx(0.3), pytest.approx(0.6)]
