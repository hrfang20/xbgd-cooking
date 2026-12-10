#!/usr/bin/env python3
"""Build the Windows executable with PyInstaller.

Examples
--------
    python scripts/build_exe.py
    python scripts/build_exe.py --onedir
    python scripts/build_exe.py --name StarboundCodex --clean

The default is a single-file windowed executable at
``dist/StarboundCodex.exe``.  Use ``--onedir`` when startup time matters more
than a single distributable file.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_NAME = "StarboundCodex"

EXCLUDES = [
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DExtras",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DRender",
    "PySide6.QtBluetooth",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtNfc",
    "PySide6.QtNetworkAuth",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtPositioning",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtSensors",
    "PySide6.QtSerialPort",
    "PySide6.QtSpatialAudio",
    "PySide6.QtSql",
    "PySide6.QtStateMachine",
    "PySide6.QtTest",
    "PySide6.QtTextToSpeech",
    "PySide6.QtWebChannel",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebSockets",
]


def _add_data(source: Path, destination: str) -> str:
    return f"{source}{os.pathsep}{destination}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the Starbound Codex exe")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--onedir", action="store_true", help="Build a folder instead of one file")
    mode.add_argument("--onefile", action="store_true", help="Build a single file (default)")
    parser.add_argument("--name", default=DEFAULT_NAME, help="Executable name")
    parser.add_argument("--no-clean", action="store_true", help="Keep PyInstaller work cache")
    parser.add_argument("--skip-data-check", action="store_true", help="Skip data validation")
    parser.add_argument(
        "--skip-permission-fix",
        action="store_true",
        help="Do not normalize output ACL/integrity",
    )
    parser.add_argument(
        "--strict-permissions",
        action="store_true",
        help="Fail the build if permission normalization fails",
    )
    args = parser.parse_args()

    if not args.skip_data_check:
        check = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "verify_data.py")],
            cwd=ROOT,
            text=True,
        )
        if check.returncode != 0:
            print("数据校验失败，已停止打包。", file=sys.stderr)
            return check.returncode

    icon = ROOT / "assets" / "app_icon.ico"
    if not icon.is_file():
        print("缺少 assets/app_icon.ico，正在生成…")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "make_icons.py")], cwd=ROOT, check=True)

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--windowed",
        "--onedir" if args.onedir else "--onefile",
        "--name",
        args.name,
        "--icon",
        str(icon),
        "--add-data",
        _add_data(ROOT / "assets", "assets"),
        "--add-data",
        _add_data(ROOT / "data" / "materials.json", "data"),
        "--add-data",
        _add_data(ROOT / "data" / "recipes.json", "data"),
        "--collect-data",
        "zhconv",
        "--paths",
        str(ROOT / "src"),
        "--distpath",
        str(ROOT / "dist"),
        "--workpath",
        str(ROOT / "build" / "pyinstaller"),
        "--specpath",
        str(ROOT / "build" / "pyinstaller-spec"),
        "--log-level",
        "INFO",
    ]
    if not args.no_clean:
        command.append("--clean")
    for module in EXCLUDES:
        command.extend(["--exclude-module", module])
    command.append(str(ROOT / "src" / "main.py"))

    print("运行命令：")
    print(" ".join(f'"{part}"' if " " in part else part for part in command))
    result = subprocess.run(command, cwd=ROOT)
    if result.returncode != 0:
        return result.returncode

    if args.onedir:
        exe = ROOT / "dist" / args.name / f"{args.name}.exe"
    else:
        exe = ROOT / "dist" / f"{args.name}.exe"
    if not exe.is_file():
        print(f"打包结束但未找到 {exe}", file=sys.stderr)
        return 1

    # PyInstaller defaults to asInvoker.  Verify the embedded manifest so a
    # future toolchain change cannot silently request administrator rights.
    manifest_ok = _check_manifest(exe)
    if not manifest_ok:
        print("警告：未能确认 manifest 为 asInvoker，请检查 PE 资源。", file=sys.stderr)

    permission_ok = True
    if not args.skip_permission_fix:
        target = ROOT / "dist" / (args.name if args.onedir else f"{args.name}.exe")
        permission_ok = _fix_permissions(target)
        if not permission_ok and args.strict_permissions:
            size_mb = exe.stat().st_size / (1024 * 1024)
            print(f"\n构建产物已生成，但权限标准化失败：{exe}（{size_mb:.1f} MB）", file=sys.stderr)
            return 1

    size_mb = exe.stat().st_size / (1024 * 1024)
    print(f"\n构建成功：{exe}")
    print(f"大小：{size_mb:.1f} MB")
    print(f"manifest asInvoker: {'PASS' if manifest_ok else 'UNKNOWN'}")
    print(f"权限标准化: {'PASS' if permission_ok else 'FAILED（见上方说明）'}")
    print(f"自检：{exe} --self-test --screenshot dist/smoke-test.png")
    return 0


def _check_manifest(exe: Path) -> bool:
    try:
        import pefile

        pe = pefile.PE(str(exe), fast_load=True)
        pe.parse_data_directories(
            directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]]
        )
        for entry in pe.DIRECTORY_ENTRY_RESOURCE.entries:
            if entry.id != 24:  # RT_MANIFEST
                continue
            for name in entry.directory.entries:
                for lang in name.directory.entries:
                    data = pe.get_data(
                        lang.data.struct.OffsetToData, lang.data.struct.Size
                    )
                    text = data.decode("utf-8", "replace")
                    if 'level="asInvoker"' in text and 'uiAccess="false"' in text:
                        return True
    except Exception as exc:  # pragma: no cover - diagnostic only
        print(f"manifest 检查失败: {exc}", file=sys.stderr)
    return False


def _fix_permissions(target: Path) -> bool:
    script = ROOT / "scripts" / "fix_exe_permissions.ps1"
    if not script.is_file():
        print(f"警告：找不到权限修复脚本 {script}", file=sys.stderr)
        return False
    command = [
        "powershell.exe",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script),
        "-Path",
        str(target),
        "-Quiet",
    ]
    print("\n运行权限标准化…")
    # Windows PowerShell 5.1 cannot load PowerShell 7's Security module. Let
    # the child initialize its own module paths instead of inheriting pwsh's.
    permission_env = {key: value for key, value in os.environ.items()
                      if key.lower() != "psmodulepath"}
    result = subprocess.run(command, cwd=ROOT, env=permission_env)
    if result.returncode == 0:
        print("权限标准化：PASS")
        return True
    print("权限标准化：FAILED。请在普通 Windows PowerShell 中运行：", file=sys.stderr)
    print(
        "  powershell -NoProfile -ExecutionPolicy Bypass "
        f'-File "{script}" -Path "{target}"',
        file=sys.stderr,
    )
    return False


if __name__ == "__main__":
    raise SystemExit(main())
