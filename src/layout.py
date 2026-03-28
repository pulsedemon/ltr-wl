"""Pure-math layout computation for the TV wall."""

from __future__ import annotations

import math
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
) -> list[tuple[str, int, int]]:
    """Compute (char, x, y) for each non-space character in text.

    Lays characters out in a centered grid with gaps for spaces and
    random jitter per window. Wraps to multiple rows if needed.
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

    result: list[tuple[str, int, int]] = []
    for i, slot in enumerate(slots):
        if slot is None:
            continue
        col = i % max_cols
        row = i // max_cols
        x = origin_x + col * tile + random.randint(-JITTER, JITTER)
        y = origin_y + row * tile + random.randint(-JITTER, JITTER)
        result.append((slot, x, y))

    return result


def compute_noise_positions(
    letter_count: int,
    screen_x: int,
    screen_y: int,
    screen_w: int,
    screen_h: int,
) -> list[tuple[int, int]]:
    """Compute (x, y) for noise windows in concentric rings around screen center."""
    count = max(letter_count * 2, 10)
    cx = screen_x + screen_w // 2
    cy = screen_y + screen_h // 2
    half_w = screen_w // 2
    half_h = screen_h // 2
    min_x = screen_x
    max_x = screen_x + screen_w - WIDTH
    min_y = screen_y
    max_y = screen_y + screen_h - HEIGHT

    results: list[tuple[int, int]] = []
    for i in range(count):
        angle = (2.0 * math.pi * i / count) + random.uniform(-0.3, 0.3)
        ring = 0.55 + 0.30 * (i % 2) + random.uniform(-0.08, 0.08)
        rx = int(cx + half_w * ring * math.cos(angle))
        ry = int(cy + half_h * ring * math.sin(angle))
        rx = max(min_x, min(rx, max_x))
        ry = max(min_y, min(ry, max_y))
        results.append((rx, ry))
    return results


def assign_spawn_times(
    noise_count: int,
    letter_count: int,
) -> tuple[list[float], list[float]]:
    """Return (noise_times, letter_times) for staggered window spawning.

    Noise: random times in [0.0, 1.5]
    Letters: evenly spaced in [1.0, 2.0], left-to-right order
    """
    noise_times = sorted(random.uniform(0.0, 1.5) for _ in range(noise_count))
    if letter_count <= 1:
        letter_times = [1.5][:letter_count]
    else:
        step = 1.0 / (letter_count - 1)
        letter_times = [1.0 + i * step for i in range(letter_count)]
    return noise_times, letter_times
