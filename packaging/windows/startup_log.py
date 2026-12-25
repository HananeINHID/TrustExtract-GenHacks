"""Startup-only diagnostics. Never log document inputs or environment values."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import logging
import os
from pathlib import Path
import tempfile
import traceback

_logger = logging.getLogger("trustextract.startup")
_log_path: Path | None = None


def configure(role: str, console: bool = False) -> Path:
    global _log_path
    default = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "TrustExtract" / "logs"
    directory = Path(os.environ.get("TRUSTEXTRACT_LOG_DIR", str(default)))
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError:
        directory = Path(tempfile.gettempdir()) / "TrustExtract" / "logs"
        directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    _log_path = directory / f"{role}-{stamp}-{os.getpid()}.log"
    handler = logging.FileHandler(_log_path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    _logger.handlers.clear()
    _logger.addHandler(handler)
    _logger.setLevel(logging.INFO)
    _logger.propagate = False
    if console:
        stream = logging.StreamHandler()
        stream.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        _logger.addHandler(stream)
    # Model loading emits stage names through this existing logger.
    model_logger = logging.getLogger("trustextract.local.ner.startup")
    model_logger.handlers.clear()
    model_logger.addHandler(handler)
    if console:
        model_logger.addHandler(stream)
    model_logger.setLevel(logging.INFO)
    model_logger.propagate = False
    return _log_path


def event(stage: str, outcome: str) -> None:
    _logger.info("stage=%s outcome=%s", stage, outcome)


@contextmanager
def stage(name: str):
    event(name, "begin")
    try:
        yield
    except BaseException as exc:
        # Keep the full stack and exception type without the message or locals.
        # Dependency exception messages can contain environment or input data.
        _logger.error("stage=%s outcome=failed exception=%s\n%s",
                      name, type(exc).__name__, "".join(traceback.format_tb(exc.__traceback__)))
        raise
    else:
        event(name, "success")
