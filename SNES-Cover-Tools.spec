# -*- mode: python ; coding: utf-8 -*-
# Gera dist\SNES-Cover-Tools.exe (arquivo unico, sem console).
#   python -m PyInstaller SNES-Cover-Tools.spec --noconfirm

a = Analysis(
    ['tools/snes_cover_tools_gui.py'],
    pathex=['tools'],
    binaries=[],
    datas=[('tools/app.ico', '.'), ('tools/font_snes.bin', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['capstone', 'scipy', 'matplotlib', 'pandas'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='SNES-Cover-Tools',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    icon=['tools/app.ico'],
)
