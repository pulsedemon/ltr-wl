# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for building ltr-wl as a single executable."""

a = Analysis(
    ["ltr_wl/standalone.py"],
    pathex=[],
    binaries=[],
    datas=[("ltr_wl/shaders", "ltr_wl/shaders")],
    hiddenimports=[
        "moderngl._store",
        "sounddevice",
        "_sounddevice_data",
        "glfw",
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ltr-wl",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    codesign_identity=None,
    entitlements_file=None,
)
