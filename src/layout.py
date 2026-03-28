"""Pure-math layout computation for the TV wall."""

from __future__ import annotations

import random

WIDTH = 128
HEIGHT = 128
GAP = 16
JITTER = 15


def compute_letter_positions(
    text: str,
    screen_x: int,
    screen_y: int,
    screen_w: int,
    screen_h: int,
) -> tuple[list[tuple[str, int, int, int, int]], set[tuple[int, int]]]:
    """Compute (char, x, y, col, row) for each non-space character in text.

    Lays characters out in a centered grid with gaps for spaces and
    random jitter per window. Wraps to multiple rows if needed.

    Returns (positions, occupied_cells) where occupied_cells is the set
    of (col, row) grid cells taken by letters (pre-jitter).
    """
    tile = WIDTH + GAP
    max_cols = max(1, screen_w // tile)

    slots: list[str | None] = []
    for ch in text.upper():
        slots.append(ch if ch != " " else None)

    rows_needed = max(1, (len(slots) + max_cols - 1) // max_cols)

    cols_this_message = min(len(slots), max_cols)
    grid_w = cols_this_message * tile - GAP
    grid_h = rows_needed * tile - GAP
    origin_x = screen_x + (screen_w - grid_w) // 2
    origin_y = screen_y + (screen_h - grid_h) // 2

    result: list[tuple[str, int, int, int, int]] = []
    occupied: set[tuple[int, int]] = set()
    for i, slot in enumerate(slots):
        if slot is None:
            continue
        col = i % max_cols
        row = i // max_cols
        occupied.add((col, row))
        x = origin_x + col * tile + random.randint(-JITTER, JITTER)
        y = origin_y + row * tile + random.randint(-JITTER, JITTER)
        result.append((slot, x, y, col, row))

    return result, occupied


def compute_noise_positions(
    occupied_cells: set[tuple[int, int]],
    screen_x: int,
    screen_y: int,
    screen_w: int,
    screen_h: int,
) -> list[tuple[int, int, int, int]]:
    """Fill every grid cell not occupied by a letter with a noise window."""
    tile = WIDTH + GAP
    cols = max(1, screen_w // tile)
    rows = max(1, screen_h // tile)

    # Center the grid on screen
    grid_w = cols * tile - GAP
    grid_h = rows * tile - GAP
    origin_x = screen_x + (screen_w - grid_w) // 2
    origin_y = screen_y + (screen_h - grid_h) // 2

    results: list[tuple[int, int, int, int]] = []
    for row in range(rows):
        for col in range(cols):
            if (col, row) in occupied_cells:
                continue
            x = origin_x + col * tile + random.randint(-JITTER, JITTER)
            y = origin_y + row * tile + random.randint(-JITTER, JITTER)
            results.append((x, y, col, row))

    random.shuffle(results)
    return results


def grid_dimensions(screen_w: int, screen_h: int) -> tuple[int, int]:
    """Return (total_cols, total_rows) for the window grid."""
    tile = WIDTH + GAP
    return max(1, screen_w // tile), max(1, screen_h // tile)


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
