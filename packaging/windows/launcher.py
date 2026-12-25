"""Windows entry point for the packaged desktop workspace."""
from __future__ import annotations

import functools
import http.server
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request
from startup_log import configure, event, stage

ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
WEB = ROOT / "web"
MODEL = ROOT / "model"
DATA = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "TrustExtract"


def health() -> dict:
    with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2) as response:
        return json.load(response)


def child_command(mode: str) -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, mode]
    return [sys.executable, str(Path(__file__).resolve()), mode]


def serve_companion(port: int = 8000) -> None:
    prepare_model_paths()
    import_runtime()
    with stage("service.import"):
        import uvicorn
        from trustextract_local.api import app

    class ObservedServer(uvicorn.Server):
        async def startup(self, sockets=None):
            with stage("service.startup"):
                await super().startup(sockets=sockets)
            if self.started:
                event("api.listening", "success")

    with stage("service.configure"):
        config = uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False, log_config=None)
    with stage("service.protocols"):
        config.load()
    with stage("service.run"):
        try:
            ObservedServer(config).run()
        except KeyboardInterrupt:
            event("service.interrupt", "requested")


def prepare_model_paths() -> None:
    with stage("paths.resolve"):
        os.environ["NER_MODEL_PATH"] = str(MODEL)
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
    with stage("model.files"):
        for name in ("config.json", "label2id.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json"):
            if not (MODEL / name).is_file():
                raise FileNotFoundError("Required model artifact missing")


def import_runtime() -> None:
    with stage("torch.import"):
        import torch
    with stage("transformers.import"):
        from transformers import AutoTokenizer, AutoModelForTokenClassification


def diagnostic() -> int:
    prepare_model_paths()
    import_runtime()
    with stage("ner.import"):
        from trustextract_local.models.ner_model import NerModel
    with stage("ner.initialize"):
        model = NerModel(MODEL)
        model._load_model()
    with stage("ner.predict"):
        findings = model.predict("Marie Dupont travaille à Paris.")
    event("ner.entity_count", str(len(findings)))
    return 0


class StaticHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


def serve_web() -> None:
    handler = functools.partial(StaticHandler, directory=str(WEB))
    with http.server.ThreadingHTTPServer(("127.0.0.1", 5173), handler) as server:
        server.serve_forever()


def stop_child(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    # Only children created by this launcher are stopped.
    try:
        import signal
        process.send_signal(signal.CTRL_BREAK_EVENT)
        process.wait(timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        process.terminate()
        process.wait()


def launch(debug: bool = False) -> int:
    import webbrowser
    if not (WEB / "index.html").is_file() or not (MODEL / "model.safetensors").is_file():
        print("Installation incomplete. Reinstall TrustExtract.")
        return 1
    temp = DATA / "temp"
    temp.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update(TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp))
    children: list[subprocess.Popen] = []
    try:
        try:
            existing = health()
        except (OSError, ValueError, urllib.error.URLError):
            existing = {}
        if existing:
            if existing.get("service") == "TrustExtract Local API" and existing.get("model_loaded"):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:5173/", timeout=2) as page:
                        is_workspace = b"<title>TrustExtract</title>" in page.read(65536)
                    if is_workspace:
                        webbrowser.open("http://127.0.0.1:5173/")
                        return 0
                except (OSError, urllib.error.URLError):
                    pass
            print("Port 8000 is already in use. Close the existing workspace before starting.")
            return 1
        flags = subprocess.CREATE_NEW_PROCESS_GROUP
        with stage("companion.create"):
            companion = subprocess.Popen(
                child_command("--companion-debug" if debug else "--companion"),
                cwd=ROOT, env=env, creationflags=flags,
                stdout=None if debug else subprocess.DEVNULL,
                stderr=None if debug else subprocess.DEVNULL,
            )
        children.append(companion)
        deadline = time.monotonic() + 300
        while time.monotonic() < deadline:
            if companion.poll() is not None:
                event("companion.exit", str(companion.returncode))
                print(f"The local companion could not start (exit {companion.returncode}). See the startup logs.")
                return 1
            try:
                state = health()
                if state.get("service") == "TrustExtract Local API" and state.get("model_loaded"):
                    break
            except (OSError, ValueError, urllib.error.URLError):
                pass
            time.sleep(2)
        else:
            event("companion.wait", "timeout")
            print("The local model did not become available within five minutes. See the startup logs.")
            return 1
        with stage("web.create"):
            web = subprocess.Popen(child_command("--web"), cwd=ROOT, env=env, creationflags=flags,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        children.append(web)
        for _ in range(30):
            if web.poll() is not None:
                print("The workspace could not start. Port 5173 may be in use.")
                return 1
            try:
                with urllib.request.urlopen("http://127.0.0.1:5173/", timeout=1):
                    break
            except (OSError, urllib.error.URLError):
                time.sleep(1)
        else:
            print("The workspace did not start.")
            return 1
        webbrowser.open("http://127.0.0.1:5173/")
        print("TrustExtract is running. Press Ctrl+C to close the workspace.")
        while all(child.poll() is None for child in children):
            time.sleep(1)
        print("A workspace component stopped.")
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for child in reversed(children):
            stop_child(child)


if __name__ == "__main__":
    args = sys.argv[1:]
    debug_port = len(args) == 3 and args[:2] == ["--companion-debug", "--port"]
    role = "companion" if args in (["--companion"], ["--companion-debug"]) or debug_port else (
        "diagnostic" if args == ["--diagnostic"] else "launcher"
    )
    log_path = configure(role, console=args in (["--diagnostic"], ["--companion-debug"]) or debug_port)
    event("process.start", "success")
    try:
        if args in (["--companion"], ["--companion-debug"]) or debug_port:
            port = int(args[2]) if debug_port else 8000
            if not 1024 <= port <= 65535:
                raise ValueError("Invalid diagnostic port")
            serve_companion(port)
            result = 0
        elif args == ["--diagnostic"]:
            result = diagnostic()
        elif args == ["--web"]:
            serve_web()
            result = 0
        else:
            result = launch(debug=args == ["--debug"])
    except Exception:
        # Stage handlers record stack frames without exception messages.
        event("process.exit", "failed")
        print(f"TrustExtract startup failed. Log: {log_path}", file=sys.stderr)
        result = 1
    event("process.exit", str(result))
    raise SystemExit(result)
