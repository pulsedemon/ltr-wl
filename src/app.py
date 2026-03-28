"""GLFW window creation, input handling, and main loop."""

import glfw

from . import io_npy, macos_always_on_top
from .render import Renderer
from .scene import Scene

WIDTH = 128
HEIGHT = 128


def run(initial_state=None) -> None:
    if not glfw.init():
        raise RuntimeError("Failed to initialize GLFW")

    # Window hints
    glfw.window_hint(glfw.FLOATING, glfw.TRUE)
    glfw.window_hint(glfw.RESIZABLE, glfw.FALSE)
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, glfw.TRUE)

    window = glfw.create_window(WIDTH, HEIGHT, "npy", None, None)
    if not window:
        glfw.terminate()
        raise RuntimeError("Failed to create GLFW window")

    glfw.make_context_current(window)
    macos_always_on_top.ensure_on_top(window)

    renderer = Renderer(WIDTH, HEIGHT)
    scene = Scene()

    if initial_state is not None:
        scene.from_array(initial_state)

    # --- key callback ---
    def on_key(_win, key, _scancode, action, _mods):
        if action != glfw.PRESS:
            return
        if key in (glfw.KEY_ESCAPE, glfw.KEY_Q):
            glfw.set_window_should_close(_win, True)
        elif key == glfw.KEY_S:
            io_npy.save_preset("preset.npy", scene.to_array())
        elif key == glfw.KEY_F:
            io_npy.dump_framebuffer(renderer.ctx, "frame.npy", WIDTH, HEIGHT)

    glfw.set_key_callback(window, on_key)

    # --- main loop ---
    last_time = glfw.get_time()
    while not glfw.window_should_close(window):
        glfw.poll_events()

        now = glfw.get_time()
        dt = now - last_time
        last_time = now

        scene.update(dt)
        renderer.draw(scene.get_uniforms())
        glfw.swap_buffers(window)

    renderer.release()
    glfw.destroy_window(window)
    glfw.terminate()
