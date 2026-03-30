"""macOS opt-in to keep all application windows above other apps.

Uses ctypes to call into the Objective-C runtime and set
NSWindow.level = NSFloatingWindowLevel on every NSApplication window.
"""

from __future__ import annotations

import os
import sys


def fallback_enabled() -> bool:
    """Return whether macOS always-on-top mode is explicitly enabled."""
    value = os.environ.get("LTR_WL_MACOS_ALWAYS_ON_TOP", "")
    return value.lower() in {"1", "true", "yes", "on"}


def ensure_on_top(glfw_window: object) -> bool:  # noqa: ARG001
    """Raise all application windows above other apps.

    The *glfw_window* parameter is accepted for API compatibility but unused.
    """
    if sys.platform != "darwin" or not fallback_enabled():
        return False
    try:
        import ctypes
        import ctypes.util

        objc_path = ctypes.util.find_library("objc")
        if objc_path is None:
            print("macos_always_on_top: objc library not found", file=sys.stderr)
            return False
        objc = ctypes.cdll.LoadLibrary(objc_path)
    except OSError as exc:
        print(
            f"macos_always_on_top: failed to load objc runtime: {exc}",
            file=sys.stderr,
        )
        return False

    try:
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]

        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]

        objc.objc_msgSend.restype = ctypes.c_void_p
        objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

        ns_app = objc.objc_msgSend(
            objc.objc_getClass(b"NSApplication"),
            objc.sel_registerName(b"sharedApplication"),
        )

        windows = objc.objc_msgSend(ns_app, objc.sel_registerName(b"windows"))
        # -[NSArray count] returns NSUInteger, not a pointer — use a
        # dedicated CFUNCTYPE so 0 comes back as ``0`` instead of ``None``.
        _count_type = ctypes.CFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p)
        count = _count_type(objc.objc_msgSend)(windows, objc.sel_registerName(b"count"))

        if not isinstance(count, int) or count < 0 or count > 10000:
            print(
                f"macos_always_on_top: unexpected window count: {count!r}",
                file=sys.stderr,
            )
            return False

        # setLevel: expects an NSInteger argument
        set_level_sel = objc.sel_registerName(b"setLevel:")
        ns_floating_window_level = 3  # CGWindowLevelForKey(kCGFloatingWindowLevelKey)
        obj_at_index_sel = objc.sel_registerName(b"objectAtIndex:")

        # Create distinct CFUNCTYPE callables so argtypes don't alias
        _obj_at_type = ctypes.CFUNCTYPE(
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_ulong,
        )
        _set_level_type = ctypes.CFUNCTYPE(
            None,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_long,
        )
        obj_at_fn = _obj_at_type(("objc_msgSend", objc))
        set_level_fn = _set_level_type(("objc_msgSend", objc))

        for i in range(count):
            win = obj_at_fn(windows, obj_at_index_sel, i)
            set_level_fn(win, set_level_sel, ns_floating_window_level)

    except (ctypes.ArgumentError, TypeError, ValueError, OSError) as exc:
        import traceback

        print(
            f"macos_always_on_top: error setting window levels: {exc}\n"
            + traceback.format_exc(),
            file=sys.stderr,
        )
        return False

    return True
