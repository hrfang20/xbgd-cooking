"""Regression coverage for launching Windows PowerShell from pwsh."""
from pathlib import Path
from types import SimpleNamespace

import build_exe


def test_permission_fix_uses_child_default_module_paths(monkeypatch):
    monkeypatch.setenv("PSModulePath", "C:/PowerShell7/Modules")
    monkeypatch.setenv("BUILD_TEST_MARKER", "preserved")
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(build_exe.subprocess, "run", run)
    assert build_exe._fix_permissions(Path("dist/StarboundCodex.exe"))
    command, options = calls[0]
    assert command[0] == "powershell.exe"
    assert not any(key.lower() == "psmodulepath" for key in options["env"])
    assert options["env"]["BUILD_TEST_MARKER"] == "preserved"
