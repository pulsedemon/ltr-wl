"""ModernGL rendering: context, shader program, fullscreen quad, draw."""

from __future__ import annotations

from pathlib import Path

import moderngl
import numpy as np

SHADER_DIR = Path(__file__).parent / "shaders"

_shader_cache: dict[str, str] = {}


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
        vertices = np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4")
        vbo = self.ctx.buffer(vertices.tobytes())
        self.vao = self.ctx.vertex_array(self.prog, [(vbo, "2f", "in_pos")])

        # Cache uniform objects to avoid repeated program lookups
        self._uniform_cache: dict[str, moderngl.Uniform] = {}
        for name in self.prog:
            member = self.prog[name]
            if isinstance(member, moderngl.Uniform):
                self._uniform_cache[name] = member

        self.prog["u_resolution"].value = (float(width), float(height))

    def draw(self, uniforms: dict[str, float]) -> None:
        self.ctx.clear(0.0, 0.0, 0.0)
        for name, value in uniforms.items():
            u = self._uniform_cache.get(name)
            if u is not None:
                u.value = value
        self.vao.render(moderngl.TRIANGLE_STRIP)

    def release(self) -> None:
        self.vao.release()
        self.prog.release()
        self.ctx.release()
