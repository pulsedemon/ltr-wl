> **HISTORICAL:** This plan was written before implementation and does not reflect the final code. See the actual source files for current behavior.

# Glitchy TV Wall Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transform npy from a uniform window grid into a glitchy TV wall that takes a text message as CLI input and displays it across a staggered swarm of 128x128 windows — letter windows with CRT glitch effects, noise windows with per-window visual variation.

**Architecture:** New `layout.py` module handles all layout math (letter grid positions, noise scatter, spawn timing). `render.py` gains configurable shader paths. `app.py` is rewritten to use a `WindowState` dataclass, staggered spawning, and per-window uniforms. A new `glyph.frag` shader renders glitchy bitmap characters.

**Tech Stack:** Python 3.10+, GLFW, ModernGL, NumPy, GLSL 330 core.

**Spec:** `docs/superpowers/specs/2026-03-27-glitchy-tv-wall-design.md`

---

## File Structure

| File | Action | Responsibility |
|---|---|---|
| `src/layout.py` | **Create** | Pure-math layout computation: letter grid positions, noise scatter, spawn times |
| `src/shaders/glyph.frag` | **Create** | Glitchy bitmap character fragment shader |
| `src/render.py` | **Modify** | Accept `vert`/`frag` shader filenames as constructor args |
| `src/app.py` | **Rewrite** | WindowState dataclass, staggered spawning, per-window uniforms, two renderer types |
| `src/__main__.py` | **Modify** | Add positional `text` argument, pass to `app.run()` |
| `tests/test_layout.py` | **Create** | Tests for layout computation |
| `tests/test_scene.py` | **No change** | Existing tests still pass |
| `tests/test_io_npy.py` | **No change** | Existing tests still pass |

---

### Task 1: Create layout module with letter grid computation

**Files:**
- Create: `src/layout.py`
- Create: `tests/test_layout.py`

- [ ] **Step 1: Write failing tests for `compute_letter_positions`**

Create `tests/test_layout.py`:

```python
"""Tests for src.layout — pure-math layout computation."""

from __future__ import annotations

from src.layout import compute_letter_positions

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
        # Centered on screen (within jitter tolerance)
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
        # B should be further right than A (space creates a gap)
        assert positions[1][1] > positions[0][1]

    def test_wraps_to_multiple_rows(self):
        # With screen_w=400 and tile size 128+16=144, max 2 chars per row
        positions = compute_letter_positions(
            "ABCD", screen_x=0, screen_y=0, screen_w=400, screen_h=800
        )
        assert len(positions) == 4
        # First two should be on a higher row than last two
        assert positions[0][2] < positions[2][2]

    def test_respects_screen_offset(self):
        positions = compute_letter_positions(
            "A", screen_x=100, screen_y=50, screen_w=1920, screen_h=1080
        )
        _, x, y = positions[0]
        assert x >= 100
        assert y >= 50
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_layout.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.layout'`

- [ ] **Step 3: Write `compute_letter_positions` implementation**

Create `src/layout.py`:

```python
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
) -> list[tuple[str, int, int]]:
    """Compute (char, x, y) for each non-space character in text.

    Lays characters out in a centered grid with gaps for spaces and
    random jitter per window. Wraps to multiple rows if needed.
    """
    tile = WIDTH + GAP
    max_cols = max(1, screen_w // tile)

    # Build a grid of slots — spaces get a slot but no window
    slots: list[str | None] = []
    for ch in text.upper():
        slots.append(ch if ch != " " else None)

    rows_needed = max(1, (len(slots) + max_cols - 1) // max_cols)

    # Center the grid on screen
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_layout.py -v`
Expected: All 5 tests PASS

- [ ] **Step 5: Commit**

```bash
git add src/layout.py tests/test_layout.py
git commit -m "feat: add layout module with letter grid computation"
```

---

### Task 2: Add noise window scatter and spawn timing to layout module

**Files:**
- Modify: `src/layout.py`
- Modify: `tests/test_layout.py`

- [ ] **Step 1: Write failing tests for `compute_noise_positions` and `assign_spawn_times`**

Append to `tests/test_layout.py`:

```python
from src.layout import assign_spawn_times, compute_noise_positions


class TestComputeNoisePositions:
    def test_count_is_2x_letters_minimum_10(self):
        positions = compute_noise_positions(
            letter_count=3, screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert len(positions) == 10  # min(3*2, 10) = 10

    def test_count_scales_with_letters(self):
        positions = compute_noise_positions(
            letter_count=20, screen_x=0, screen_y=0, screen_w=1920, screen_h=1080
        )
        assert len(positions) == 40  # 20 * 2

    def test_positions_within_screen(self):
        positions = compute_noise_positions(
            letter_count=5, screen_x=100, screen_y=50, screen_w=800, screen_h=600
        )
        for x, y in positions:
            assert 100 <= x <= 100 + 800 - 128
            assert 50 <= y <= 50 + 600 - 128


class TestAssignSpawnTimes:
    def test_noise_before_letters(self):
        noise_times, letter_times = assign_spawn_times(
            noise_count=10, letter_count=5
        )
        assert len(noise_times) == 10
        assert len(letter_times) == 5
        # All noise windows start spawning at or before letter windows
        assert max(noise_times) <= max(letter_times)

    def test_noise_spans_0_to_1_5(self):
        noise_times, _ = assign_spawn_times(noise_count=10, letter_count=5)
        assert min(noise_times) >= 0.0
        assert max(noise_times) <= 1.5

    def test_letter_times_are_ordered(self):
        _, letter_times = assign_spawn_times(noise_count=10, letter_count=5)
        assert letter_times == sorted(letter_times)

    def test_letter_spans_1_to_2(self):
        _, letter_times = assign_spawn_times(noise_count=10, letter_count=5)
        assert min(letter_times) >= 1.0
        assert max(letter_times) <= 2.0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_layout.py -v`
Expected: FAIL with `ImportError: cannot import name 'compute_noise_positions'`

- [ ] **Step 3: Write implementations**

Append to `src/layout.py`:

```python
def compute_noise_positions(
    letter_count: int,
    screen_x: int,
    screen_y: int,
    screen_w: int,
    screen_h: int,
) -> list[tuple[int, int]]:
    """Compute (x, y) for noise windows scattered randomly on screen."""
    count = max(letter_count * 2, 10)
    max_x = screen_x + screen_w - WIDTH
    max_y = screen_y + screen_h - HEIGHT
    return [
        (random.randint(screen_x, max_x), random.randint(screen_y, max_y))
        for _ in range(count)
    ]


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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_layout.py -v`
Expected: All 12 tests PASS

- [ ] **Step 5: Run ruff**

Run: `ruff check src/layout.py tests/test_layout.py && ruff format src/layout.py tests/test_layout.py`
Expected: All checks passed, files formatted

- [ ] **Step 6: Commit**

```bash
git add src/layout.py tests/test_layout.py
git commit -m "feat: add noise scatter and spawn timing to layout module"
```

---

### Task 3: Make Renderer accept configurable shader paths

**Files:**
- Modify: `src/render.py`

- [ ] **Step 1: Modify `Renderer.__init__` to accept shader filenames**

Edit `src/render.py` — change the constructor signature and shader loading:

```python
class Renderer:
    def __init__(
        self,
        width: int = 128,
        height: int = 128,
        vert: str = "scene.vert",
        frag: str = "scene.frag",
    ) -> None:
        self.ctx = moderngl.create_context()
        self.ctx.enable(moderngl.NOTHING)
        self.width = width
        self.height = height

        vert_src = (SHADER_DIR / vert).read_text()
        frag_src = (SHADER_DIR / frag).read_text()

        self.prog = self.ctx.program(
            vertex_shader=vert_src,
            fragment_shader=frag_src,
        )

        # Fullscreen quad as triangle strip: (-1,-1), (1,-1), (-1,1), (1,1)
        vertices = np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4")
        vbo = self.ctx.buffer(vertices.tobytes())
        self.vao = self.ctx.vertex_array(self.prog, [(vbo, "2f", "in_pos")])

        self.prog["u_resolution"].value = (float(width), float(height))
```

- [ ] **Step 2: Run existing tests to verify nothing broke**

Run: `pytest -v`
Expected: All 18 tests PASS (Renderer constructor call in app.py still uses defaults)

- [ ] **Step 3: Run ruff and pyright**

Run: `ruff check src/render.py && ruff format --check src/render.py`
Expected: All checks passed

- [ ] **Step 4: Commit**

```bash
git add src/render.py
git commit -m "feat: make Renderer accept configurable shader paths"
```

---

### Task 4: Create the glyph fragment shader

**Files:**
- Create: `src/shaders/glyph.frag`

- [ ] **Step 1: Create `glyph.frag`**

Create `src/shaders/glyph.frag`:

```glsl
#version 330 core

in vec2 v_uv;
out vec4 frag_color;

uniform float u_time;
uniform float u_seed;
uniform float u_hue;
uniform float u_char;
uniform vec2 u_resolution;

// --- procedural hash ---

float hash(vec2 p) {
    p = fract(p * vec2(443.897, 441.423));
    p += dot(p, p.yx + 19.19);
    return fract(p.x * p.y);
}

// --- 5x7 bitmap font ---
// Each character is stored as 7 rows of 5 bits, packed into a single float.
// Bit layout per row: bit4=left, bit0=right.  Rows packed low-to-high.

float char_A = 6503764.0;   // 0x633126F4
float char_B = 16267326.0;  // 0xF84A1E3E (skipped, see lookup)

// Full charset via segment lookup
float glyph_line(int ch, int row) {
    // 5x7 pixel font for printable ASCII 32-126
    // Returns a 5-bit pattern for the given row (0=top, 6=bottom)

    // Space
    if (ch == 32) return 0.0;

    // Digits 0-9
    if (ch == 48) { // 0
        int d[7] = int[7](14,17,19,21,25,17,14);
        return float(d[row]);
    }
    if (ch == 49) { // 1
        int d[7] = int[7](4,12,4,4,4,4,14);
        return float(d[row]);
    }
    if (ch == 50) { // 2
        int d[7] = int[7](14,17,1,2,4,8,31);
        return float(d[row]);
    }
    if (ch == 51) { // 3
        int d[7] = int[7](31,2,4,2,1,17,14);
        return float(d[row]);
    }
    if (ch == 52) { // 4
        int d[7] = int[7](2,6,10,18,31,2,2);
        return float(d[row]);
    }
    if (ch == 53) { // 5
        int d[7] = int[7](31,16,30,1,1,17,14);
        return float(d[row]);
    }
    if (ch == 54) { // 6
        int d[7] = int[7](6,8,16,30,17,17,14);
        return float(d[row]);
    }
    if (ch == 55) { // 7
        int d[7] = int[7](31,1,2,4,8,8,8);
        return float(d[row]);
    }
    if (ch == 56) { // 8
        int d[7] = int[7](14,17,17,14,17,17,14);
        return float(d[row]);
    }
    if (ch == 57) { // 9
        int d[7] = int[7](14,17,17,15,1,2,12);
        return float(d[row]);
    }

    // Uppercase A-Z
    if (ch == 65) { // A
        int d[7] = int[7](14,17,17,31,17,17,17);
        return float(d[row]);
    }
    if (ch == 66) { // B
        int d[7] = int[7](30,17,17,30,17,17,30);
        return float(d[row]);
    }
    if (ch == 67) { // C
        int d[7] = int[7](14,17,16,16,16,17,14);
        return float(d[row]);
    }
    if (ch == 68) { // D
        int d[7] = int[7](28,18,17,17,17,18,28);
        return float(d[row]);
    }
    if (ch == 69) { // E
        int d[7] = int[7](31,16,16,30,16,16,31);
        return float(d[row]);
    }
    if (ch == 70) { // F
        int d[7] = int[7](31,16,16,30,16,16,16);
        return float(d[row]);
    }
    if (ch == 71) { // G
        int d[7] = int[7](14,17,16,19,17,17,14);
        return float(d[row]);
    }
    if (ch == 72) { // H
        int d[7] = int[7](17,17,17,31,17,17,17);
        return float(d[row]);
    }
    if (ch == 73) { // I
        int d[7] = int[7](14,4,4,4,4,4,14);
        return float(d[row]);
    }
    if (ch == 74) { // J
        int d[7] = int[7](7,2,2,2,2,18,12);
        return float(d[row]);
    }
    if (ch == 75) { // K
        int d[7] = int[7](17,18,20,24,20,18,17);
        return float(d[row]);
    }
    if (ch == 76) { // L
        int d[7] = int[7](16,16,16,16,16,16,31);
        return float(d[row]);
    }
    if (ch == 77) { // M
        int d[7] = int[7](17,27,21,21,17,17,17);
        return float(d[row]);
    }
    if (ch == 78) { // N
        int d[7] = int[7](17,17,25,21,19,17,17);
        return float(d[row]);
    }
    if (ch == 79) { // O
        int d[7] = int[7](14,17,17,17,17,17,14);
        return float(d[row]);
    }
    if (ch == 80) { // P
        int d[7] = int[7](30,17,17,30,16,16,16);
        return float(d[row]);
    }
    if (ch == 81) { // Q
        int d[7] = int[7](14,17,17,17,21,18,13);
        return float(d[row]);
    }
    if (ch == 82) { // R
        int d[7] = int[7](30,17,17,30,20,18,17);
        return float(d[row]);
    }
    if (ch == 83) { // S
        int d[7] = int[7](14,17,16,14,1,17,14);
        return float(d[row]);
    }
    if (ch == 84) { // T
        int d[7] = int[7](31,4,4,4,4,4,4);
        return float(d[row]);
    }
    if (ch == 85) { // U
        int d[7] = int[7](17,17,17,17,17,17,14);
        return float(d[row]);
    }
    if (ch == 86) { // V
        int d[7] = int[7](17,17,17,17,10,10,4);
        return float(d[row]);
    }
    if (ch == 87) { // W
        int d[7] = int[7](17,17,17,21,21,27,17);
        return float(d[row]);
    }
    if (ch == 88) { // X
        int d[7] = int[7](17,17,10,4,10,17,17);
        return float(d[row]);
    }
    if (ch == 89) { // Y
        int d[7] = int[7](17,17,10,4,4,4,4);
        return float(d[row]);
    }
    if (ch == 90) { // Z
        int d[7] = int[7](31,1,2,4,8,16,31);
        return float(d[row]);
    }

    // Punctuation
    if (ch == 33) { // !
        int d[7] = int[7](4,4,4,4,4,0,4);
        return float(d[row]);
    }
    if (ch == 63) { // ?
        int d[7] = int[7](14,17,1,2,4,0,4);
        return float(d[row]);
    }
    if (ch == 46) { // .
        int d[7] = int[7](0,0,0,0,0,0,4);
        return float(d[row]);
    }
    if (ch == 44) { // ,
        int d[7] = int[7](0,0,0,0,0,4,8);
        return float(d[row]);
    }
    if (ch == 45) { // -
        int d[7] = int[7](0,0,0,14,0,0,0);
        return float(d[row]);
    }
    if (ch == 39) { // '
        int d[7] = int[7](4,4,0,0,0,0,0);
        return float(d[row]);
    }
    if (ch == 58) { // :
        int d[7] = int[7](0,4,0,0,0,4,0);
        return float(d[row]);
    }
    if (ch == 47) { // /
        int d[7] = int[7](1,1,2,4,8,16,16);
        return float(d[row]);
    }

    // Unknown character: filled block
    return 31.0;
}

float get_glyph(vec2 uv, int ch) {
    // Map UV (0-1) to 5x7 grid with padding
    // Leave ~20% padding on each side
    vec2 glyph_uv = (uv - 0.15) / 0.7;
    if (glyph_uv.x < 0.0 || glyph_uv.x > 1.0 || glyph_uv.y < 0.0 || glyph_uv.y > 1.0)
        return 0.0;

    int col = int(glyph_uv.x * 5.0);
    int row = int(glyph_uv.y * 7.0);
    col = clamp(col, 0, 4);
    row = clamp(row, 0, 6);

    float bits = glyph_line(ch, row);
    int bit_index = 4 - col;  // bit4 = leftmost column
    return float(int(bits) >> bit_index & 1);
}

// --- HSV to RGB ---

vec3 hsv2rgb(vec3 c) {
    vec3 p = abs(fract(c.xxx + vec3(1.0, 2.0/3.0, 1.0/3.0)) * 6.0 - 3.0);
    return c.z * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), c.y);
}

void main() {
    vec2 uv = v_uv;
    int ch = int(u_char);
    float t = u_time;
    float seed = u_seed;

    // --- Glitch: RGB channel split ---
    float split_amt = 0.015 + 0.01 * sin(t * 3.7 + seed * 10.0);
    vec2 offset_r = vec2(split_amt * sin(t * 5.1 + seed), split_amt * cos(t * 3.3));
    vec2 offset_b = vec2(-split_amt * cos(t * 4.7), split_amt * sin(t * 6.1 + seed));

    float glyph_r = get_glyph(uv + offset_r, ch);
    float glyph_g = get_glyph(uv, ch);
    float glyph_b = get_glyph(uv + offset_b, ch);

    // --- Base color from hue ---
    vec3 base_color = hsv2rgb(vec3(u_hue / 6.2832, 0.9, 1.0));

    vec3 col = vec3(
        glyph_r * base_color.r,
        glyph_g * base_color.g,
        glyph_b * base_color.b
    );

    // --- Scanlines ---
    float scanline = 0.8 + 0.2 * sin((uv.y * u_resolution.y * 1.5) + t * 5.0 + seed * 20.0);
    col *= scanline;

    // --- Static noise ---
    float noise_intensity = 0.1 + 0.15 * sin(t * 2.3 + seed * 7.0);
    float noise = hash(uv * u_resolution + vec2(t * 100.0, seed)) * noise_intensity;
    col += vec3(noise);

    // --- Brightness flicker ---
    float flicker = 0.7 + 0.3 * sin(t * 8.0 + seed * 13.0)
                        * sin(t * 13.0 + seed * 5.0);
    col *= flicker;

    // --- Slight background glow so the TV isn't fully black ---
    float bg = 0.03 + 0.02 * sin(t * 1.5 + seed);
    col = max(col, vec3(bg) * base_color * 0.3);

    // --- CRT vignette ---
    float vig = 1.0 - 0.5 * length(uv - 0.5);
    col *= vig;

    frag_color = vec4(col, 1.0);
}
```

- [ ] **Step 2: Verify the shader file compiles (manual smoke test)**

This will be validated when we run the app in the final task. The shader uses only GLSL 330 core features and the same vertex shader (`scene.vert`) as the existing scene shader.

- [ ] **Step 3: Commit**

```bash
git add src/shaders/glyph.frag
git commit -m "feat: add glyph fragment shader with CRT glitch effects"
```

---

### Task 5: Rewrite app.py with WindowState, staggered spawning, and per-window uniforms

**Files:**
- Modify: `src/app.py`

- [ ] **Step 1: Rewrite `src/app.py`**

Replace the entire contents of `src/app.py` with:

```python
"""GLFW window creation, staggered spawning, per-window rendering."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import glfw
import moderngl as _mgl
import numpy as np

from . import io_npy, layout, macos_always_on_top
from .render import Renderer
from .scene import Scene

WIDTH = 128
HEIGHT = 128


@dataclass
class WindowState:
    """Per-window metadata for rendering and spawning."""

    kind: str  # "letter" or "noise"
    x: int
    y: int
    char: str  # the character (letter windows only, "" for noise)
    seed: float
    hue_offset: float
    speed: float  # time multiplier (noise: 0.5-2.0, letter: 1.0)
    spawn_time: float
    window: object | None = None
    renderer: Renderer | None = None


def _make_uniforms(scene: Scene, ws: WindowState) -> dict[str, float]:
    """Build per-window uniforms from global scene state + window offsets."""
    base = scene.get_uniforms()
    base["u_seed"] = ws.seed
    base["u_hue"] = (base["u_hue"] + ws.hue_offset) % (2.0 * math.pi)
    base["u_time"] = base["u_time"] * ws.speed
    if ws.kind == "letter":
        base["u_char"] = float(ord(ws.char))
    return base


def _spawn_window(ws: WindowState) -> bool:
    """Create a GLFW window + renderer for the given WindowState. Returns True on success."""
    win = glfw.create_window(WIDTH, HEIGHT, "npy", None, None)
    if not win:
        return False
    glfw.set_window_pos(win, ws.x, ws.y)
    glfw.make_context_current(win)
    glfw.swap_interval(0)

    _mgl._store.default_context = None  # type: ignore[attr-defined]

    frag = "glyph.frag" if ws.kind == "letter" else "scene.frag"
    ws.renderer = Renderer(WIDTH, HEIGHT, frag=frag)
    ws.window = win
    return True


def run(
    text: str,
    initial_state: np.ndarray[tuple[int], np.dtype[np.float32]] | None = None,
) -> None:
    if not glfw.init():
        raise RuntimeError("Failed to initialize GLFW")

    # Window hints
    glfw.window_hint(glfw.FLOATING, glfw.TRUE)
    glfw.window_hint(glfw.RESIZABLE, glfw.FALSE)
    glfw.window_hint(glfw.DECORATED, glfw.FALSE)
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, glfw.TRUE)

    # Screen dimensions
    monitor = glfw.get_primary_monitor()
    sx, sy, sw, sh = glfw.get_monitor_workarea(monitor)

    # --- Compute layout ---
    letter_positions = layout.compute_letter_positions(text, sx, sy, sw, sh)
    noise_positions = layout.compute_noise_positions(
        len(letter_positions), sx, sy, sw, sh
    )
    noise_times, letter_times = layout.assign_spawn_times(
        len(noise_positions), len(letter_positions)
    )

    # --- Build WindowState list ---
    pending: list[WindowState] = []

    for i, (x, y) in enumerate(noise_positions):
        pending.append(
            WindowState(
                kind="noise",
                x=x,
                y=y,
                char="",
                seed=random.uniform(0.0, 100.0),
                hue_offset=random.uniform(0.0, 2.0 * math.pi),
                speed=random.uniform(0.5, 2.0),
                spawn_time=noise_times[i],
            )
        )

    for i, (ch, x, y) in enumerate(letter_positions):
        pending.append(
            WindowState(
                kind="letter",
                x=x,
                y=y,
                char=ch,
                seed=random.uniform(0.0, 100.0),
                hue_offset=random.uniform(0.0, 2.0 * math.pi),
                speed=1.0,
                spawn_time=letter_times[i],
            )
        )

    # Sort by spawn time
    pending.sort(key=lambda ws: ws.spawn_time)

    active: list[WindowState] = []

    scene = Scene()
    if initial_state is not None:
        scene.from_array(initial_state)

    # --- key callback ---
    should_quit = False

    def on_key(
        _win: object, key: int, _scancode: int, action: int, _mods: int
    ) -> None:
        nonlocal should_quit
        if action != glfw.PRESS:
            return
        if key in (glfw.KEY_ESCAPE, glfw.KEY_Q):
            should_quit = True
        elif key == glfw.KEY_S:
            io_npy.save_preset("preset.npy", scene.to_array())
        elif key == glfw.KEY_F and active:
            ws0 = active[0]
            if ws0.window and ws0.renderer:
                glfw.make_context_current(ws0.window)
                io_npy.dump_framebuffer(ws0.renderer.ctx, "frame.npy", WIDTH, HEIGHT)

    # --- main loop ---
    start_time = glfw.get_time()
    last_time = start_time
    on_top_set = False

    while not should_quit:
        glfw.poll_events()

        now = glfw.get_time()
        dt = now - last_time
        last_time = now
        elapsed = now - start_time

        # Spawn pending windows
        while pending and pending[0].spawn_time <= elapsed:
            ws = pending.pop(0)
            if _spawn_window(ws):
                glfw.set_key_callback(ws.window, on_key)
                active.append(ws)

                if not on_top_set:
                    macos_always_on_top.ensure_on_top(ws.window)
                    on_top_set = True

        if any(
            glfw.window_should_close(ws.window)
            for ws in active
            if ws.window
        ):
            break

        scene.update(dt)

        for ws in active:
            if ws.window and ws.renderer:
                glfw.make_context_current(ws.window)
                uniforms = _make_uniforms(scene, ws)
                ws.renderer.draw(uniforms)
                glfw.swap_buffers(ws.window)

    # Cleanup
    for ws in active:
        if ws.window and ws.renderer:
            glfw.make_context_current(ws.window)
            ws.renderer.release()
            glfw.destroy_window(ws.window)
    glfw.terminate()
```

- [ ] **Step 2: Run ruff**

Run: `ruff check src/app.py && ruff format src/app.py`
Expected: All checks passed

- [ ] **Step 3: Commit**

```bash
git add src/app.py
git commit -m "feat: rewrite app with WindowState, staggered spawning, per-window uniforms"
```

---

### Task 6: Update `__main__.py` to accept text argument

**Files:**
- Modify: `src/__main__.py`

- [ ] **Step 1: Update `__main__.py`**

Replace the contents of `src/__main__.py` with:

```python
"""Entry point: python -m src "YOUR MESSAGE" """

from __future__ import annotations

import argparse

from . import io_npy
from .app import run


def main() -> None:
    parser = argparse.ArgumentParser(description="Glitchy TV wall")
    parser.add_argument("text", type=str, help="message to display across the TV grid")
    parser.add_argument("--preset", type=str, help="path to a .npy preset file")
    args = parser.parse_args()

    initial_state = None
    if args.preset:
        initial_state = io_npy.load_preset(args.preset)

    run(args.text, initial_state)


main()
```

- [ ] **Step 2: Run ruff**

Run: `ruff check src/__main__.py && ruff format --check src/__main__.py`
Expected: All checks passed

- [ ] **Step 3: Commit**

```bash
git add src/__main__.py
git commit -m "feat: add positional text argument to CLI"
```

---

### Task 7: Run full verification

**Files:** None (read-only verification)

- [ ] **Step 1: Run the full lint/type/test suite**

Run: `ruff check . && ruff format --check . && pyright && pytest`

Expected:
- ruff: All checks passed
- ruff format: All files already formatted
- pyright: 0 errors (warnings OK for third-party stubs)
- pytest: All tests pass, coverage >= 70%

- [ ] **Step 2: Smoke test the app**

Run: `python -m src "HELLO WORLD"`

Expected:
- Noise windows appear first at random positions (~10+ windows)
- Then letter windows pop in left-to-right spelling "HELLOWORLD"
- Each letter is rendered with glitchy CRT effects (scanlines, RGB split, static, flicker)
- Noise windows show the psychedelic ray-marching animation, each with different colors/speeds
- ESC quits cleanly

- [ ] **Step 3: Commit any final fixes if needed**

If any issues were found in step 1 or 2, fix and commit. Otherwise skip.
