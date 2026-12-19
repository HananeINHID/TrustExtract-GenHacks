#!/usr/bin/env python3
"""Prepare the loopback Local AI Companion using CPU-only model runtime."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL_AI = ROOT / "local-ai"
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


def main() -> int:
    launcher = python_launcher()
    environment = LOCAL_AI / ".venv"
    if not environment.exists():
        subprocess.run([*launcher, "-m", "venv", str(environment)], check=True)
    python = environment / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if not python.is_file():
        raise RuntimeError(f"The Local AI virtual environment is incomplete: {python}")
    check = subprocess.run([str(python), "-c", "import torch"], capture_output=True, check=False)
    if check.returncode:
        subprocess.run(
            [str(python), "-m", "pip", "install", "torch", "--index-url", "https://download.pytorch.org/whl/cpu"],
            check=True,
        )
    subprocess.run(
        [str(python), "-m", "pip", "install", "-r", str(LOCAL_AI / "requirements-companion-runtime.txt")],
        check=True,
    )
    for script in ("prepare_local_ai.py", "verify_local_model.py"):
        subprocess.run([str(python), str(ROOT / "scripts" / script)], check=True)
    print("Setup complete. Start the service with python scripts/start_local_ai.py.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
