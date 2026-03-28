"""ModernGL rendering: context, shader program, fullscreen quad, draw."""

from __future__ import annotations

from pathlib import Path

import moderngl
import numpy as np

SHADER_DIR = Path(__file__).parent / "shaders"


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

    def draw(self, uniforms: dict[str, float]) -> None:
        self.ctx.clear(0.0, 0.0, 0.0)
        for name, value in uniforms.items():
            if name in self.prog:
                self.prog[name].value = value
        self.vao.render(moderngl.TRIANGLE_STRIP)

    def release(self) -> None:
        self.vao.release()
        self.prog.release()
        self.ctx.release()
