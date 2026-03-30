"""ModernGL rendering: context, shader program, fullscreen quad, draw."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import NamedTuple

import moderngl
import numpy as np


def _get_shader_dir() -> Path:
    """Resolve shader directory, supporting PyInstaller frozen builds."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "ltr_wl" / "shaders"
    return Path(__file__).parent / "shaders"


SHADER_DIR = _get_shader_dir()

_shader_cache: dict[str, str] = {}


class SceneUniforms(NamedTuple):
    """Uniform values for the scene (noise) shader, in draw_fast order."""

    u_time: float
    u_seed: float
    u_chaos: float
    u_chaos_clock: float
    u_hue: float
    u_rot_cos: float
    u_rot_sin: float
    u_flash: float


class GlyphUniforms(NamedTuple):
    """Uniform values for the glyph (letter) shader, in draw_fast order."""

    u_time: float
    u_seed: float
    u_chaos_clock: float
    u_hue: float
    u_char: float
    u_flash: float


# Derived from NamedTuple fields — stays in sync automatically
SCENE_UNIFORM_ORDER: tuple[str, ...] = SceneUniforms._fields
GLYPH_UNIFORM_ORDER: tuple[str, ...] = GlyphUniforms._fields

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

        self.vbo = self.ctx.buffer(_QUAD_VERTICES)
        self.vao = self.ctx.vertex_array(self.prog, [(self.vbo, "2f", "in_pos")])
        self._released = False

        # Cache uniform objects to avoid repeated program lookups
        self._uniform_cache: dict[str, moderngl.Uniform] = {}
        for name in self.prog:
            member = self.prog[name]
            if isinstance(member, moderngl.Uniform):
                self._uniform_cache[name] = member

        u_res = self.prog["u_resolution"]
        if isinstance(u_res, moderngl.Uniform):
            u_res.value = (float(width), float(height))

        # Build ordered uniform list for fast-path drawing.
        # Only two shader types supported; defaults to SCENE_UNIFORM_ORDER
        # for unrecognized shaders. Add explicit mapping for new shader types.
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

    def draw_fast(self, values: SceneUniforms | GlyphUniforms) -> None:
        """Draw with pre-ordered uniform values (no dict/string overhead)."""
        if self._released:
            msg = "draw_fast called on released Renderer"
            raise RuntimeError(msg)
        self.ctx.clear(0.0, 0.0, 0.0)
        for u, v in zip(self._ordered_uniforms, values, strict=True):
            u.value = v
        self.vao.render(moderngl.TRIANGLE_STRIP)

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        for resource in (self.vao, self.vbo, self.prog, self.ctx):
            try:
                resource.release()
            except (moderngl.Error, OSError) as exc:
                name = type(resource).__name__
                print(f"Renderer.release({name}): {exc}", file=sys.stderr)
