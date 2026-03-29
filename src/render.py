"""ModernGL rendering: context, shader program, fullscreen quad, draw."""

from __future__ import annotations

from pathlib import Path

import moderngl
import numpy as np

SHADER_DIR = Path(__file__).parent / "shaders"

_shader_cache: dict[str, str] = {}

# Fixed uniform orders for tuple-based fast path
# (must match _make_scene_values / _make_glyph_values in app.py)
SCENE_UNIFORM_ORDER: tuple[str, ...] = (
    "u_time",
    "u_seed",
    "u_chaos",
    "u_chaos_clock",
    "u_hue",
    "u_rot_cos",
    "u_rot_sin",
    "u_flash",
)
GLYPH_UNIFORM_ORDER: tuple[str, ...] = (
    "u_time",
    "u_seed",
    "u_chaos_clock",
    "u_hue",
    "u_char",
    "u_flash",
)

# Pre-computed fullscreen quad vertices (avoids per-Renderer NumPy allocation)
_QUAD_VERTICES: bytes = np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4").tobytes()


def _load_shader(name: str) -> str:
    """Load shader source, caching to avoid redundant disk reads."""
    if name not in _shader_cache:
        _shader_cache[name] = (SHADER_DIR / name).read_text()
    return _shader_cache[name]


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

        self.prog = self.ctx.program(
            vertex_shader=_load_shader(vert),
            fragment_shader=_load_shader(frag),
        )

        # Fullscreen quad as triangle strip: (-1,-1), (1,-1), (-1,1), (1,1)
        vbo = self.ctx.buffer(_QUAD_VERTICES)
        self.vao = self.ctx.vertex_array(self.prog, [(vbo, "2f", "in_pos")])

        # Cache uniform objects to avoid repeated program lookups
        self._uniform_cache: dict[str, moderngl.Uniform] = {}
        for name in self.prog:
            member = self.prog[name]
            if isinstance(member, moderngl.Uniform):
                self._uniform_cache[name] = member

        self.prog["u_resolution"].value = (float(width), float(height))

        # Build ordered uniform list for fast-path drawing
        order = GLYPH_UNIFORM_ORDER if frag == "glyph.frag" else SCENE_UNIFORM_ORDER
        self._ordered_uniforms: list[moderngl.Uniform] = []
        for n in order:
            if n in self._uniform_cache:
                self._ordered_uniforms.append(self._uniform_cache[n])
            else:
                msg = f"Required uniform {n!r} not found in shader {frag!r}"
                raise ValueError(msg)

    def draw(self, uniforms: dict[str, float]) -> None:
        self.ctx.clear(0.0, 0.0, 0.0)
        for name, value in uniforms.items():
            u = self._uniform_cache.get(name)
            if u is None:
                msg = f"Unknown uniform {name!r}"
                raise ValueError(msg)
            u.value = value
        self.vao.render(moderngl.TRIANGLE_STRIP)

    def draw_fast(self, values: tuple[float, ...]) -> None:
        """Draw with pre-ordered uniform values (no dict/string overhead)."""
        self.ctx.clear(0.0, 0.0, 0.0)
        for u, v in zip(self._ordered_uniforms, values, strict=True):
            u.value = v
        self.vao.render(moderngl.TRIANGLE_STRIP)

    def release(self) -> None:
        self.vao.release()
        self.prog.release()
        self.ctx.release()
