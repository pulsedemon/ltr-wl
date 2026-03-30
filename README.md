# ltr-wl

A GPU-accelerated "glitchy TV wall" that displays text messages across a grid of 128x128 pixel windows. Each window renders ray-marched 3D psychedelic scenes or bitmap characters with CRT-style glitch effects. A chaos clock progressively escalates distortion over 30 seconds, driving chromatic aberration, scanline artifacts, window drift, and character mutation toward full sensory overload.

Built with GLFW + ModernGL + NumPy.

## Requirements

- Python 3.11+
- GPU with OpenGL 3.3+ support
- [PortAudio](http://www.portaudio.com/) for audio (optional — the app runs fine without it)
  - macOS: `brew install portaudio`
  - Linux: `apt install libportaudio2`

## Installation

```bash
pip install -e .
```

## Usage

```bash
ltr-wl "HELLO WORLD"
ltr-wl "YOUR MESSAGE" --preset preset.npy    # Load saved animation state
ltr-wl "YOUR MESSAGE" --profile              # Enable per-frame timing
```

Or run as a module:

```bash
python -m ltr_wl "HELLO WORLD"
```

### Controls

| Key / Action | Effect |
|---|---|
| **Esc** / **Q** | Quit |
| **S** | Save current animation state to `preset.npy` |
| **F** | Dump framebuffer of first window to `frame.npy` |
| **Left Click** | Flash window + play a tone (frequency mapped to grid position) |

## How It Works

The screen fills with a grid of 128x128 floating windows. Letter windows spell out your message using a 5x7 bitmap font rendered in a fragment shader with CRT glitch effects (RGB split, scanlines, band displacement, static noise). Noise windows render ray-marched 3D scenes with FBM-displaced SDF geometry, neon color palettes, and chromatic aberration.

A **chaos clock** ramps from 0 to 1 over 30 seconds (square-root curve), progressively driving:

- Window position drift and jitter
- Glitch-outs (black, static, or frozen frames)
- Letter mutation to random characters
- Noise window respawning with new parameters
- Intensified chromatic aberration, posterization, and scanlines
- Random bright flashes

Each window gets unique seeds, hue offsets, and animation speeds for visual variety. Round-robin render groups keep the frame rate smooth across many windows.

## Architecture

```
__main__.py  CLI args
     |
  app.py     GLFW window grid, main loop, input handling
   /    \
scene.py  render.py    Pure state vs GPU rendering
  |          |
NumPy     ModernGL + GLSL shaders
```

| Module | Role |
|---|---|
| `scene.py` | Animation state (time, chaos, hue). Pure NumPy, no GPU. |
| `render.py` | ModernGL context, shader compilation, fullscreen quad rendering. |
| `app.py` | GLFW window grid, input callbacks, chaos behaviors, main loop. |
| `layout.py` | Pure math for grid positioning, letter placement, spawn timing. |
| `audio.py` | Tone synthesis via chromatic scale mapping and `sounddevice`. |
| `io_npy.py` | Save/load animation presets and framebuffer dumps as `.npy` files. |
| `shaders/scene.frag` | Ray-marching shader with FBM noise, SDF geometry, neon palette. |
| `shaders/glyph.frag` | Bitmap font shader with CRT glitch effects. |

## Development

```bash
pip install -e ".[dev]"

ruff check .          # Lint
ruff format .         # Format
pyright               # Type check (strict mode)
pytest                # Test with 70% coverage threshold
```

Pre-commit hooks run ruff automatically on commit.

## Notes

- Text is uppercased. The font covers 0-9, A-Z, and common punctuation (`! ? . , - ' : /`). Other characters render as filled blocks.
- On macOS, set `LTR_WL_MACOS_ALWAYS_ON_TOP=1` to force windows above other apps (uses the Cocoa `NSWindow.setLevel` API via ctypes).

## License

[MIT](LICENSE)
