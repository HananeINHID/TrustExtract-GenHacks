#!/usr/bin/env python3
"""Install TrustExtract's Python environments and frontend dependencies."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUPPORTED = {(3, 11), (3, 12), (3, 13)}


def python_launcher() -> list[str]:
    candidates = []
    if shutil.which("py"):
        candidates.extend([["py", f"-3.{minor}"] for minor in (13, 12, 11)])
    candidates.extend([[name] for name in ("python", "python3") if shutil.which(name)])
    for command in candidates:
        result = subprocess.run(
            [*command, "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
            capture_output=True, text=True, check=False,
        )
        try:
            version = tuple(map(int, result.stdout.strip().split(".")))
        except ValueError:
            continue
        if result.returncode == 0 and version in SUPPORTED:
            return command
    raise RuntimeError("Install Python 3.11, 3.12, or 3.13 and retry.")


def venv_python(directory: Path, launcher: list[str]) -> Path:
    environment = directory / ".venv"
    if not environment.exists():
        subprocess.run([*launcher, "-m", "venv", str(environment)], check=True)
    executable = environment / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if not executable.is_file():
        raise RuntimeError(f"The virtual environment is incomplete: {executable}")
    subprocess.run([str(executable), "-m", "pip", "install", "--upgrade", "pip"], check=True)
    return executable


def main() -> int:
    launcher = python_launcher()
    for name in ("local-ai", "cloud-ai"):
        directory = ROOT / name
        python = venv_python(directory, launcher)
        subprocess.run([str(python), "-m", "pip", "install", "-r", str(directory / "requirements.txt")], check=True)
    npm = "npm.cmd" if sys.platform == "win32" else "npm"
    if not shutil.which(npm):
        raise RuntimeError("Node.js and npm are required to build the Firebase AI Logic web client.")
    subprocess.run([npm, "install"], cwd=ROOT / "frontend", check=True)
    print("Setup complete. Copy .env.example files before connecting Firebase or model services.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
