# -*- mode: python ; coding: utf-8 -*-
import sys
import os

spec_dir = os.path.dirname(os.path.abspath(SPEC))


a = Analysis(
    ["src/main.py"],
    pathex=[os.path.join(spec_dir, "build/nonoha-sealed")],
    binaries=[],
    datas=[(os.path.join(spec_dir, "plugins/cv-nodes/cv_nodes/static"), "cv_nodes/static"), (os.path.join(spec_dir, "plugins/user-nodes/user_nodes/static"), "user_nodes/static")],
    hiddenimports=["audio_nodes", "cv_nodes", "user_nodes", "genai_nodes"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="nonoha-engine",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="nonoha-engine/assets/icon.ico",
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=["MSVCP140.dll"],
    name="otoshigure",
)
