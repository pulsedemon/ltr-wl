# Glitchy TV Wall — Design Spec

> **HISTORICAL:** This spec was the original design document. The implementation
> diverged in several areas: noise windows fill the entire screen grid instead of
> 2x letter count; spawn timing is 0-5s not 0-2s; positions are grid-aligned with
> jitter not randomly scattered; scene.py and scene.frag were heavily modified
> (chaos clock, uniforms, visual effects). See the source code for current behavior.

## Problem

The program currently tiles the screen with a uniform grid of identical 128x128 windows all rendering the same animation. It's a cool demo but not insane. Every window shows the same frame — there's no individuality, no message, no chaos.

## Goal

Transform npy into a **glitchy TV wall** that takes a text message as input and displays it across a swarm of 128x128 windows. Letter windows show individual characters with broken-CRT effects. Noise windows show the psychedelic ray-marching animation with per-window variation. Windows stagger in rapidly at random positions, building chaos before the message materializes.

## CLI Interface

```
python -m src "SOME TEXT"
python -m src "SOME TEXT" --preset preset.npy
```

The text message is a required positional argument. `--preset` remains optional for restoring animation state. ESC still quits.

## Window Layout

### Two window categories

**Letter windows:** One per non-space character in the input. Positioned in a typographic grid layout:
- Compute rows/columns based on message length and screen dimensions
- Center the text grid on screen
- Add small random jitter (10-20px per window) so it doesn't look sterile
- Characters wrap to new rows if the message is longer than one row

**Noise windows:** 2x the letter count (minimum 10), scattered at truly random positions across the monitor work area. These provide the visual chaos backdrop.

### Spawn behavior

Windows appear in rapid bursts over ~2 seconds total:
1. **Phase 1 (~0-1.5s):** Noise windows appear in random order, a few per frame
2. **Phase 2 (~1.0-2.0s):** Letter windows pop in left-to-right (reading order) with brief delays between each, overlapping with the tail end of noise spawning

All windows are 128x128, undecorated, always-on-top.

## Glyph Shader (`glyph.frag`)

Renders a single character with broken-TV effects.

### Character rendering

Procedural bitmap font in GLSL. Each ASCII character is encoded as a 5x7 pixel grid packed into bit patterns (float constants or ivec arrays). At 128x128 resolution, the characters will be large and chunky — roughly 18x25 pixels per cell with padding.

**Uniforms:**
- `u_char` (int) — ASCII code of the character to display
- `u_time` (float) — global animation time
- `u_seed` (float) — unique per-window, drives glitch variation
- `u_hue` (float) — per-window color tint
- `u_resolution` (vec2) — window size

### Glitch effects stack

All effects are time-varying and driven by `u_seed` for per-window individuality:

1. **Scanlines:** Horizontal darkening bands scrolling vertically at varying speeds
2. **RGB channel split:** Red, green, blue channels offset by a few pixels in different directions. Offset amounts oscillate over time.
3. **Static noise:** Random pixel noise overlay with flickering intensity
4. **Brightness flicker:** Whole-window brightness randomly dims and spikes, simulating a bad CRT connection
5. **Color tint:** Base color derived from `u_hue` so letters aren't monochrome — the message is a rainbow

### Vertex shader

Reuse the existing `scene.vert` (pass-through UV mapping). No need for a separate `glyph.vert`.

## Noise Shader (Modified `scene.frag`)

The existing ray-marching shader stays as-is, but now receives per-window parameter variation.

### Per-window uniforms

Each noise window gets unique values computed at window creation time:
- `u_seed` — random float in [0, 100] (was previously shared across all windows)
- `u_hue` — global hue + a random offset per window, so the grid is a rainbow
- `u_time` — global time * per-window speed multiplier

### Speed multiplier

A new `u_speed` uniform is **not** needed in the shader. Instead, `app.py` multiplies the global time by a per-window speed factor (0.5x to 2.0x) before passing `u_time`. The shader doesn't change — it just receives a different time value per window. This keeps the shader simple.

## Renderer Changes

`Renderer.__init__` currently hardcodes `scene.vert` and `scene.frag`. Change it to accept shader filenames as constructor arguments:

```python
class Renderer:
    def __init__(self, width, height, vert="scene.vert", frag="scene.frag"):
```

This lets `app.py` create either kind of renderer:
- `Renderer(128, 128)` — noise window (default, existing shader)
- `Renderer(128, 128, frag="glyph.frag")` — letter window

## App Changes (`app.py`)

### Window state

Each window now has associated metadata stored in a list of dataclass/namedtuple instances:

```python
@dataclass
class WindowState:
    window: object            # GLFW window handle
    renderer: Renderer
    kind: str                 # "letter" or "noise"
    char: str                 # the character (letter windows only)
    seed: float               # unique per-window seed
    hue_offset: float         # offset from global hue
    speed: float              # time multiplier (noise windows: 0.5-2.0, letter: 1.0)
    spawn_time: float         # when this window should appear (0.0 to ~2.0)
```

### Spawn loop

Replace the current "create all windows at init" with a stagger system:
1. Pre-compute all `WindowState` entries with their spawn times
2. In the main loop, check elapsed time and create windows whose `spawn_time` has passed
3. Once created, add to the active render list

### Main loop

```
while not should_quit:
    poll events
    check for new windows to spawn (based on elapsed time)
    for each active window:
        compute per-window uniforms (applying seed, hue_offset, speed)
        draw
        swap buffers
```

### Layout computation

**Letter grid:**
- Determine character count (excluding spaces)
- Compute max chars per row based on screen width / (128 + gap)
- Compute rows needed
- Center the grid on screen
- For each character: position = grid cell + random jitter (uniform in [-15, +15] px)

**Noise scatter:**
- Count = max(letter_count * 2, 10)
- Position = uniform random within monitor work area

## Scene Changes

Minimal. The `Scene` class still manages global time and animation state. Per-window uniform computation moves to `app.py`:

```python
def make_uniforms(scene: Scene, ws: WindowState) -> dict[str, float]:
    base = scene.get_uniforms()
    base["u_seed"] = ws.seed
    base["u_hue"] = (base["u_hue"] + ws.hue_offset) % (2 * math.pi)
    base["u_time"] = base["u_time"] * ws.speed
    if ws.kind == "letter":
        base["u_char"] = float(ord(ws.char))
    return base
```

## `__main__.py` Changes

```python
parser.add_argument("text", type=str, help="message to display")
```

Pass `args.text` to `app.run()`.

## Files Changed/Created

| File | Action | Description |
|---|---|---|
| `src/shaders/glyph.frag` | **Create** | Glitchy character fragment shader |
| `src/render.py` | **Modify** | Accept shader filenames as constructor args |
| `src/app.py` | **Modify** | New layout, spawn stagger, per-window state, two renderer types |
| `src/__main__.py` | **Modify** | Add positional text argument |
| `src/scene.py` | **No change** | Stays as-is; per-window logic lives in app.py |
| `src/io_npy.py` | **No change** | |
| `src/macos_always_on_top.py` | **No change** | |
| `src/shaders/scene.vert` | **No change** | Reused by both shaders |
| `src/shaders/scene.frag` | **No change** | |

## Keyboard Controls

- **ESC / Q** — Quit (unchanged)
- **S** — Save preset (unchanged)
- **F** — Dump framebuffer of first window (unchanged)

## Testing

- `test_scene.py` — existing tests still pass (Scene unchanged)
- `test_io_npy.py` — existing tests still pass
- New tests for layout computation (pure math, no GPU):
  - Letter grid positioning given screen size and message length
  - Noise window count and bounds checking
  - Per-window uniform computation
  - Spawn time ordering (noise before letters)

## Verification

1. `python -m src "HELLO WORLD"` — should spawn noise windows first, then letter windows spelling "HELLOWORLD" across the screen with glitch effects
2. `ruff check . && ruff format --check . && pyright && pytest` — all tooling passes
3. ESC quits cleanly
