"""macOS fallback to keep all application windows above other apps.

Uses ctypes to call into the Objective-C runtime and set
NSWindow.level = NSFloatingWindowLevel on every NSApplication window.
The *glfw_window* parameter is accepted for API compatibility but unused.
"""

from __future__ import annotations

import sys


def ensure_on_top(glfw_window: object) -> None:  # noqa: ARG001
    if sys.platform != "darwin":
        return
    try:
        import ctypes
        import ctypes.util

        objc_path = ctypes.util.find_library("objc")
        if objc_path is None:
            print("macos_always_on_top: objc library not found", file=sys.stderr)
            return
        objc = ctypes.cdll.LoadLibrary(objc_path)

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
        count: int = objc.objc_msgSend(windows, objc.sel_registerName(b"count"))

        # setLevel: expects an NSInteger argument
        set_level_sel = objc.sel_registerName(b"setLevel:")
        ns_floating_window_level = 3

        set_level = objc.objc_msgSend
        set_level.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long]
        set_level.restype = None

        for i in range(count):
            obj_at = objc.objc_msgSend
            obj_at.argtypes = [
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.c_ulong,
            ]
            obj_at.restype = ctypes.c_void_p
            win = obj_at(windows, objc.sel_registerName(b"objectAtIndex:"), i)
            set_level(win, set_level_sel, ns_floating_window_level)

    except Exception as exc:
        print(f"macos_always_on_top: {exc}", file=sys.stderr)
