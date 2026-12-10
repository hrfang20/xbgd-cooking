# -*- mode: python ; coding: utf-8 -*-
"""Manual PyInstaller spec (the normal path is scripts/build_exe.py).

Build from the repository root:
    pyinstaller packaging/StarboundCodex.spec --noconfirm --clean
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH).resolve().parent
datas = [
    (str(ROOT / "assets"), "assets"),
    (str(ROOT / "data" / "materials.json"), "data"),
    (str(ROOT / "data" / "recipes.json"), "data"),
]
datas += collect_data_files("zhconv")

a = Analysis(
    [str(ROOT / "src" / "main.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "PySide6.Qt3DCore",
        "PySide6.QtCharts",
        "PySide6.QtDataVisualization",
        "PySide6.QtMultimedia",
        "PySide6.QtPdf",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtSql",
        "PySide6.QtTest",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="StarboundCodex",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ROOT / "assets" / "app_icon.ico"),
    uac_admin=False,
    uac_uiaccess=False,
)
