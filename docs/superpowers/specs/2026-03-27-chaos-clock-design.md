# Chaos Clock: Escalating Insanity

> **HISTORICAL:** This spec was the original design document. The implementation
> diverged: ramp curve uses square-root `(t/30)^0.5` not quadratic; chaos has a
> 0.15 floor for organic wobble at startup; noise respawn reuses existing windows
> instead of destroy/create. See the source code for current behavior.

## Purpose

Transform the static TV wall into a living art piece that descends into visual madness over 30 seconds. A central `chaos_clock` (0→1 ramp) drives all new behaviors so the piece starts almost calm and ends in total chaos.

## Chaos Clock

- New field on `Scene`: `chaos_clock` float, 0.0→1.0 over 30 seconds
- Ramp curve: quadratic ease-in (`(t/30)^2`) — first 10s feel normal, last 10s escalate fast
- Pins at 1.0 forever after 30s
- Exposed as `u_chaos_clock` uniform to all shaders
- Existing `u_chaos` oscillation multiplied by `chaos_clock`

## Window Drift

- Every window gets per-frame positional jitter via `glfw.set_window_pos()`
- Amplitude: `chaos_clock * 8` pixels max
- Motion: smooth sin/cos random walk with per-window random phase offsets at different frequencies
- Letters drift at 50% amplitude vs noise windows
- Offset applied relative to original spawn position

## Window Lifecycle Events

All probabilities are per-frame and scale linearly with `chaos_clock`.

### Glitch-outs
- Per-frame chance: `chaos_clock * 0.02`
- Effect: window goes black, shows pure static, or freezes for 5-15 frames
- After duration expires, resumes normal rendering

### Noise Respawning
- Per-frame chance: `chaos_clock * 0.005` (noise windows only)
- Old window destroyed, new one created at random screen position
- Keeps the background alive and shifting

### Message Mutation
- Per-frame chance: `chaos_clock * 0.01` (letter windows only)
- Character swaps to random ASCII for 15-30 frames, then reverts to original
- At peak chaos the message constantly scrambles and reforms

## Shader Escalation

### Scene Shader (noise windows)
- FBM displacement: multiply by `(1.0 + chaos_clock * 2.0)`
- Camera wobble: orbit radius grows with chaos_clock, wobble frequency increases
- Color saturation pushes toward 1.0, hue cycling speed increases with chaos_clock
- Jitter amplitude scales up 3-4x at peak

### Glyph Shader (letter windows)
- RGB split amount: current range scaled up to 5x at `chaos_clock=1`
- Scanline intensity deepens, frequency drifts with chaos_clock
- Static noise intensity: up to 60% at peak (from 10-25% base)
- Brightness flicker: deeper dips, sharper spikes
- Vignette strengthens at peak

### Both Shaders
- At `chaos_clock > 0.8`: occasional full-screen white flash frames (1 frame, low probability ~0.01 per frame)

## Files to Modify

- `src/scene.py` — add `chaos_clock` field, update logic, add to uniforms/serialization
- `src/app.py` — add drift logic, glitch-out state, noise respawn, message mutation
- `src/shaders/scene.frag` — scale effects by `u_chaos_clock`
- `src/shaders/glyph.frag` — scale effects by `u_chaos_clock`
- `src/layout.py` — no changes needed
- `tests/test_scene.py` — test chaos_clock ramp and clamping
