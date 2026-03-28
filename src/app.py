"""GLFW window creation, input handling, and main loop."""

import glfw
import moderngl as _mgl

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
    glfw.window_hint(glfw.DECORATED, glfw.FALSE)
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, glfw.TRUE)

    # Compute grid to fill the screen
    monitor = glfw.get_primary_monitor()
    wx, wy, ww, wh = glfw.get_monitor_workarea(monitor)
    cols = ww // WIDTH
    rows = wh // HEIGHT

    # Create a window + renderer for each grid cell
    windows = []
    renderers = []
    for row in range(rows):
        for col in range(cols):
            win = glfw.create_window(WIDTH, HEIGHT, "npy", None, None)
            if not win:
                for w, r in zip(windows, renderers):
                    glfw.make_context_current(w)
                    r.release()
                    glfw.destroy_window(w)
                glfw.terminate()
                raise RuntimeError("Failed to create GLFW window")

            glfw.set_window_pos(win, wx + col * WIDTH, wy + row * HEIGHT)
            glfw.make_context_current(win)
            glfw.swap_interval(0)

            _mgl._store.default_context = None
            renderer = Renderer(WIDTH, HEIGHT)

            windows.append(win)
            renderers.append(renderer)

    macos_always_on_top.ensure_on_top(windows[0])

    scene = Scene()
    if initial_state is not None:
        scene.from_array(initial_state)

    # --- key callback ---
    should_quit = False

    def on_key(_win, key, _scancode, action, _mods):
        nonlocal should_quit
        if action != glfw.PRESS:
            return
        if key in (glfw.KEY_ESCAPE, glfw.KEY_Q):
            should_quit = True
        elif key == glfw.KEY_S:
            io_npy.save_preset("preset.npy", scene.to_array())
        elif key == glfw.KEY_F:
            glfw.make_context_current(windows[0])
            io_npy.dump_framebuffer(renderers[0].ctx, "frame.npy", WIDTH, HEIGHT)

    for win in windows:
        glfw.set_key_callback(win, on_key)

    # --- main loop ---
    last_time = glfw.get_time()
    while not should_quit:
        glfw.poll_events()

        if any(glfw.window_should_close(w) for w in windows):
            break

        now = glfw.get_time()
        dt = now - last_time
        last_time = now

        scene.update(dt)
        uniforms = scene.get_uniforms()

        for win, rend in zip(windows, renderers):
            glfw.make_context_current(win)
            rend.draw(uniforms)
            glfw.swap_buffers(win)

    for win, rend in zip(windows, renderers):
        glfw.make_context_current(win)
        rend.release()
        glfw.destroy_window(win)
    glfw.terminate()
