"""Pure-math layout computation for the TV wall."""

from __future__ import annotations

import random
import sys
from typing import NamedTuple


class _GridOriginBase(NamedTuple):
    origin_x: int
    origin_y: int
    cols: int
    rows: int


class GridOrigin(_GridOriginBase):
    """Origin and dimensions of the full-screen grid.

    Invariant: cols >= 1 and rows >= 1.
    """

    def __new__(
        cls,
        origin_x: int,
        origin_y: int,
        cols: int,
        rows: int,
    ) -> GridOrigin:
        if cols < 1 or rows < 1:
            msg = f"cols and rows must be >= 1, got cols={cols}, rows={rows}"
            raise ValueError(msg)
        return super().__new__(cls, origin_x, origin_y, cols, rows)


class LetterPosition(NamedTuple):
    """Position of a letter window in the grid."""

    char: str
    x: int
    y: int
    col: int
    row: int


class GridPosition(NamedTuple):
    """Position of a noise window in the grid."""

    x: int
    y: int
    col: int
    row: int


WIDTH = 128
HEIGHT = 128
GAP = 16  # pixel gap between grid cells
TILE = WIDTH + GAP
# max random offset per window (< GAP, so jittered windows stay
# within their cell stride)
JITTER = 15


def _grid_origin(
    screen_x: int, screen_y: int, screen_w: int, screen_h: int
) -> GridOrigin:
    """Return a GridOrigin for the full-screen grid."""
    cols = max(1, screen_w // TILE)
    rows = max(1, screen_h // TILE)
    grid_w = cols * TILE - GAP
    grid_h = rows * TILE - GAP
    origin_x = screen_x + (screen_w - grid_w) // 2
    origin_y = screen_y + (screen_h - grid_h) // 2
    return GridOrigin(origin_x, origin_y, cols, rows)


def grid_origin(
    screen_x: int, screen_y: int, screen_w: int, screen_h: int
) -> GridOrigin:
    """Public wrapper around the grid-origin calculation."""
    return _grid_origin(screen_x, screen_y, screen_w, screen_h)


def compute_letter_positions(
    text: str,
    screen_x: int,
    screen_y: int,
    screen_w: int,
    screen_h: int,
) -> tuple[list[LetterPosition], set[tuple[int, int]]]:
    """Compute (char, x, y, col, row) for each non-space character in text.

    Lays characters out in a centered grid with gaps for spaces and
    random jitter per window. Wraps to multiple rows if needed.

    Returns (positions, occupied_cells) where col/row and occupied_cells
    use full-screen-grid coordinates (matching compute_noise_positions).
    """
    full_ox, full_oy, max_cols, max_rows = _grid_origin(
        screen_x, screen_y, screen_w, screen_h
    )

    if not text:
        return [], set()

    slots: list[str | None] = [ch if ch != " " else None for ch in text.upper()]
    visible_slots = slots[: max_cols * max_rows]

    rows_needed = max(1, (len(visible_slots) + max_cols - 1) // max_cols)

    cols_this_message = min(len(visible_slots), max_cols)
    grid_w = cols_this_message * TILE - GAP
    grid_h = rows_needed * TILE - GAP
    origin_x = screen_x + (screen_w - grid_w) // 2
    origin_y = screen_y + (screen_h - grid_h) // 2

    result: list[LetterPosition] = []
    occupied: set[tuple[int, int]] = set()
    for i, slot in enumerate(visible_slots):
        if slot is None:
            continue
        text_col = i % max_cols
        text_row = i // max_cols
        px = origin_x + text_col * TILE
        py = origin_y + text_row * TILE
        screen_col = (px - full_ox) // TILE
        screen_row = (py - full_oy) // TILE
        occupied.add((screen_col, screen_row))
        x = px + random.randint(-JITTER, JITTER)
        y = py + random.randint(-JITTER, JITTER)
        result.append(LetterPosition(slot, x, y, screen_col, screen_row))

    return result, occupied


def compute_noise_positions(
    occupied_cells: set[tuple[int, int]],
    screen_x: int,
    screen_y: int,
    screen_w: int,
    screen_h: int,
) -> list[GridPosition]:
    """Fill every grid cell not occupied by a letter with a noise window."""
    origin_x, origin_y, cols, rows = _grid_origin(
        screen_x, screen_y, screen_w, screen_h
    )

    results: list[GridPosition] = []
    for row in range(rows):
        for col in range(cols):
            if (col, row) in occupied_cells:
                continue
            x = origin_x + col * TILE + random.randint(-JITTER, JITTER)
            y = origin_y + row * TILE + random.randint(-JITTER, JITTER)
            results.append(GridPosition(x, y, col, row))

    random.shuffle(results)
    return results


def grid_dimensions(screen_w: int, screen_h: int) -> tuple[int, int]:
    """Return (total_cols, total_rows) for the window grid."""
    g = _grid_origin(0, 0, screen_w, screen_h)
    return g.cols, g.rows


def random_grid_position(
    screen_x: int,
    screen_y: int,
    screen_w: int,
    screen_h: int,
    occupied_cells: set[tuple[int, int]] | None = None,
) -> GridPosition:
    """Return (x, y, col, row) for a random grid cell with jitter.

    If *occupied_cells* is provided, avoids those cells when any free
    cell exists. Falls back to any cell if all are occupied.
    """
    origin_x, origin_y, cols, rows = _grid_origin(
        screen_x, screen_y, screen_w, screen_h
    )
    if occupied_cells is not None:
        available = [
            (col, row)
            for row in range(rows)
            for col in range(cols)
            if (col, row) not in occupied_cells
        ]
        if available:
            col, row = random.choice(available)
        else:
            print(
                "random_grid_position: all cells occupied, placing at random",
                file=sys.stderr,
            )
            col = random.randint(0, cols - 1)
            row = random.randint(0, rows - 1)
    else:
        col = random.randint(0, cols - 1)
        row = random.randint(0, rows - 1)
    x = origin_x + col * TILE + random.randint(-JITTER, JITTER)
    y = origin_y + row * TILE + random.randint(-JITTER, JITTER)
    return GridPosition(x, y, col, row)


def assign_spawn_times(
    noise_count: int,
    letter_count: int,
) -> tuple[list[float], list[float]]:
    """Return (noise_times, letter_times) for staggered window spawning.

    Noise: random times in [0.0, 5.0], filling the screen over 5 seconds
    Letters: evenly spaced in [0.3, 0.6], appearing early
    """
    noise_times = sorted(random.uniform(0.0, 5.0) for _ in range(noise_count))
    if letter_count <= 1:
        letter_times = [0.3][:letter_count]
    else:
        step = 0.3 / (letter_count - 1)
        letter_times = [0.3 + i * step for i in range(letter_count)]
    return noise_times, letter_times
