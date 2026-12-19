from __future__ import annotations

import hmac
import logging
import re
import shutil
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import mkdtemp
from typing import Any
from uuid import uuid4

import pymupdf
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.background import BackgroundTask
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from trustextract_local.config import load_settings
from trustextract_local.preprocessing.pdf_anonymizer import anonymize_pdf
from trustextract_local.preprocessing.pdf_parser import extract_text, extract_words
from trustextract_local.preprocessing.span_mapper import map_spans_to_words
from trustextract_local.privacy.pii_detector import detect_sensitive_spans, ner_model

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_REQUEST_BYTES = MAX_UPLOAD_BYTES + 1024 * 1024
MAX_PDF_PAGES = 100
MAX_EXTRACTED_TEXT_CHARS = 200_000
SESSION_TTL_SECONDS = 30 * 60
PAIRING_HEADER = "x-trustextract-local-token"
LOOPBACK_HOSTS = ["127.0.0.1", "localhost", "::1"]

SESSIONS: dict[str, dict[str, Any]] = {}
logger = logging.getLogger("trustextract.local")


@asynccontextmanager
async def lifespan(_: FastAPI):
    _prune_abandoned_sessions()
    load_local_model()
    yield
    clean_sessions_on_shutdown()


app = FastAPI(title="TrustExtract Local API", lifespan=lifespan)


class UploadLimitMiddleware:
    """Reject oversized upload bodies before multipart parsing or disk spooling."""

    def __init__(self, application: ASGIApp, max_bytes: int) -> None:
        self.application = application
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not (
            scope["type"] == "http"
            and scope.get("path") in {"/api/v1/anonymize", "/ui/upload"}
            and scope.get("method") == "POST"
        ):
            await self.application(scope, receive, send)
            return

        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        origin = headers.get(b"origin", b"").decode("latin-1")
        settings = load_settings()
        if origin not in settings.allowed_origins:
            await self._reject(send, 403, "This origin is not authorized.")
            return
        supplied_token = headers.get(PAIRING_HEADER.encode("ascii"), b"").decode("latin-1")
        if not settings.api_token or not hmac.compare_digest(supplied_token, settings.api_token):
            await self._reject(send, 401, "Pair this browser with the Local AI Companion first.")
            return
        content_length = headers.get(b"content-length")
        if content_length:
            try:
                if int(content_length) > self.max_bytes:
                    await self._reject(send, 413, "PDF upload exceeds the 20 MiB limit.")
                    return
            except ValueError:
                await self._reject(send, 400, "Invalid Content-Length header.")
                return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue
            body.extend(message.get("body", b""))
            if len(body) > self.max_bytes:
                await self._reject(send, 413, "PDF upload exceeds the 20 MiB limit.")
                return
            if not message.get("more_body", False):
                break

        replayed = False

        async def replay_receive() -> Message:
            nonlocal replayed
            if replayed:
                return {"type": "http.disconnect"}
            replayed = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.application(scope, replay_receive, send)

    @staticmethod
    async def _reject(send: Send, status: int, detail: str) -> None:
        body = (f'{{"detail":"{detail}"}}').encode("utf-8")
        await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": body})


app.add_middleware(UploadLimitMiddleware, max_bytes=MAX_REQUEST_BYTES)

def _prune_sessions() -> None:
    cutoff = time.time() - SESSION_TTL_SECONDS
    for session_id, session in list(SESSIONS.items()):
        if session["created_at"] < cutoff:
            directory = session.get("directory")
            if directory:
                shutil.rmtree(directory, ignore_errors=True)
            SESSIONS.pop(session_id, None)


def _prune_abandoned_sessions() -> None:
    cutoff = time.time() - SESSION_TTL_SECONDS
    for directory in Path(tempfile.gettempdir()).glob("trustextract_local_*"):
        marker = directory / ".trustextract-session"
        try:
            if directory.is_dir() and marker.is_file() and directory.stat().st_mtime < cutoff:
                shutil.rmtree(directory, ignore_errors=True)
        except OSError:
            continue


def _delete_session(session_id: str) -> None:
    session = SESSIONS.pop(session_id, None)
    if session:
        shutil.rmtree(session["directory"], ignore_errors=True)


def _model_status() -> tuple[bool, bool]:
    path = ner_model.model_path
    artifacts_present = bool(
        path
        and path.is_dir()
        and all((path / name).is_file() for name in (
            "config.json", "label2id.json", "tokenizer.json", "tokenizer_config.json", "model.safetensors"
        ))
    )
    return artifacts_present, ner_model.model is not None


def load_local_model() -> None:
    artifacts_present, _ = _model_status()
    if artifacts_present:
        try:
            ner_model._load_model()
        except Exception as exc:
            # Log diagnostic category only: exception messages may include local paths.
            logger.error("model_load_failed exception_type=%s", type(exc).__name__)


def clean_sessions_on_shutdown() -> None:
    for session_id in list(SESSIONS):
        _delete_session(session_id)


@app.get("/health")
def health() -> dict[str, Any]:
    artifacts_present, loaded = _model_status()
    return {
        "status": "ok",
        "service": "TrustExtract Local API",
        "model_artifacts_present": artifacts_present,
        "model_loaded": loaded,
    }


@app.get("/ready")
def readiness() -> JSONResponse:
    artifacts_present, loaded = _model_status()
    configured_token = load_settings().api_token
    configured = bool(configured_token and len(configured_token) >= 32)
    ready = artifacts_present and loaded and configured
    body = {
        "status": "ready" if ready else "not_ready",
        "model_artifacts_present": artifacts_present,
        "model_loaded": loaded,
        "pairing_configured": configured,
    }
    return JSONResponse(body, status_code=200 if ready else 503)


def _check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is None:
        if request.url.path in {"/health", "/ready"} or (
            request.method == "GET" and request.url.path.startswith("/ui/view/")
        ) or (
            request.method == "GET"
            and request.url.path.startswith(("/ui/export/", "/ui/mock-export/"))
        ):
            return
        prefix = "/api/v1/download/"
        if (
            request.method == "GET"
            and request.url.path.startswith(prefix)
            and request.url.path[len(prefix):] in SESSIONS
        ):
            # Direct download links omit Origin on some browsers. The random
            # session ID is a one-time capability and is removed after use.
            return
        raise HTTPException(status_code=403, detail="A trusted browser origin is required.")
    if origin not in load_settings().allowed_origins:
        raise HTTPException(status_code=403, detail="This origin is not authorized.")


def _require_pairing(request: Request) -> None:
    configured = load_settings().api_token
    supplied = request.headers.get(PAIRING_HEADER, "")
    if not configured or len(configured) < 32:
        raise HTTPException(status_code=503, detail="Local pairing is not configured. Run the setup script.")
    if not hmac.compare_digest(supplied, configured):
        raise HTTPException(status_code=401, detail="Pair this browser with the Local AI Companion first.")


@app.middleware("http")
async def local_security_checks(request: Request, call_next):
    try:
        _check_origin(request)
        real_ui_path = request.url.path.startswith("/ui/") and not (
            request.url.path.startswith("/ui/view/")
            or request.url.path in {
                "/ui/mock", "/ui/mock-extract", "/ui/mock-edit", "/ui/mock-approve",
            }
            or request.url.path.startswith("/ui/mock-export/")
        )
        if request.method != "OPTIONS" and (
            request.url.path == "/api/v1/anonymize" or real_ui_path
        ):
            _require_pairing(request)
    except HTTPException as exc:
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    return await call_next(request)


# Middleware added last runs first. Validate Host before CORS can answer a
# preflight, then let CORS wrap security and upload-limit responses.
app.add_middleware(
    CORSMiddleware,
    allow_origins=load_settings().allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", PAIRING_HEADER],
    max_age=600,
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=LOOPBACK_HOSTS)


def _utf16_offset(text: str, codepoint_offset: int) -> int:
    return len(text[:codepoint_offset].encode("utf-16-le")) // 2


@app.post("/api/v1/anonymize")
async def anonymize_document(file: UploadFile = File(...)) -> dict[str, Any]:
    return await _anonymize_upload(file)


async def _anonymize_upload(file: UploadFile) -> dict[str, Any]:
    if not file.filename or Path(file.filename).suffix.lower() != ".pdf":
        raise HTTPException(status_code=415, detail="Only PDF files are supported.")

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    await file.close()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF upload exceeds the 20 MiB limit.")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="The uploaded file is not a valid PDF.")

    _prune_sessions()
    session_id = str(uuid4())
    session_dir = Path(mkdtemp(prefix="trustextract_local_"))
    (session_dir / ".trustextract-session").touch()
    input_pdf = session_dir / "original.pdf"
    output_pdf = session_dir / "anonymized.pdf"

    stage = "pdf_write"
    page_count: int | None = None
    extracted_chars = 0
    pdf_word_count = 0
    sensitive_span_count = 0
    try:
        input_pdf.write_bytes(content)
        stage = "pdf_validation"
        with pymupdf.open(input_pdf) as document:
            page_count = document.page_count
            if page_count == 0 or page_count > MAX_PDF_PAGES:
                raise HTTPException(status_code=422, detail="PDF must contain between 1 and 100 pages.")

        stage = "pdf_text_extraction"
        text = extract_text(input_pdf)
        extracted_chars = len(text)
        if not text.strip():
            raise HTTPException(
                status_code=422,
                detail="No selectable text was found. Scanned-only PDFs are not supported; OCR is unavailable.",
            )
        if len(text) > MAX_EXTRACTED_TEXT_CHARS:
            raise HTTPException(status_code=413, detail="Extracted PDF text exceeds the 200,000 character limit.")

        stage = "pdf_word_extraction"
        pdf_words = extract_words(input_pdf)
        pdf_word_count = len(pdf_words)
        stage = "ner_and_rule_detection"
        sensitive_spans = detect_sensitive_spans(text)
        sensitive_span_count = len(sensitive_spans)
        stage = "span_geometry_mapping"
        mapped_spans = map_spans_to_words(text, sensitive_spans, pdf_words)

        counters: dict[str, int] = {}
        original_to_pseudonym: dict[tuple[str, str], str] = {}
        mapping_table: dict[str, str] = {}
        reserved_tokens = set(re.findall(r"\[[A-Z]+_[1-9][0-9]*\]", text))
        for item in mapped_spans:
            original = item["text"]
            category = str(item["label"])
            key = (category, original)
            if key not in original_to_pseudonym:
                index = counters.get(category, 0)
                token = ""
                while not token or token in reserved_tokens:
                    index += 1
                    token = f"[{category}_{index}]"
                counters[category] = index
                reserved_tokens.add(token)
                original_to_pseudonym[key] = token
                mapping_table[token] = original
            item["replacement"] = original_to_pseudonym[key]

        stage = "pdf_redaction_and_reconstruction"
        anonymize_pdf(input_pdf, output_pdf, mapped_spans)
        stage = "pseudonymized_text_reconstruction"
        pseudonymized_text = text
        for item in sorted(mapped_spans, key=lambda value: value["start"], reverse=True):
            pseudonymized_text = (
                pseudonymized_text[:item["start"]]
                + item["replacement"]
                + pseudonymized_text[item["end"]:]
            )

        entities = [
            {
                "category": item["label"],
                "originalValue": item["text"],
                "pseudonym": item["replacement"],
                "startOffset": _utf16_offset(text, int(item["start"])),
                "endOffset": _utf16_offset(text, int(item["end"])),
            }
            for item in mapped_spans
        ]
        input_pdf.unlink(missing_ok=True)
        SESSIONS[session_id] = {
            "directory": session_dir,
            "pdf": output_pdf,
            "created_at": time.time(),
        }
        return {
            "sessionId": session_id,
            "originalText": text,
            "pseudonymizedText": pseudonymized_text,
            "entities": entities,
            "mappingTable": mapping_table,
            "downloadUrl": f"/api/v1/download/{session_id}",
        }
    except HTTPException:
        shutil.rmtree(session_dir, ignore_errors=True)
        raise
    except (pymupdf.FileDataError, pymupdf.EmptyFileError):
        shutil.rmtree(session_dir, ignore_errors=True)
        raise HTTPException(status_code=422, detail="The uploaded PDF could not be parsed.") from None
    except Exception as exc:
        shutil.rmtree(session_dir, ignore_errors=True)
        logger.error(
            "local_pdf_processing_failed stage=%s exception_type=%s pages=%s extracted_chars=%d pdf_words=%d detected_spans=%d",
            stage, type(exc).__name__, page_count, extracted_chars, pdf_word_count, sensitive_span_count,
        )
        raise HTTPException(
            status_code=500,
            detail=(
                f"Local PDF processing failed at stage '{stage}' ({type(exc).__name__}). "
                "See companion logs for non-sensitive diagnostics."
            ),
        ) from None


@app.get("/api/v1/download/{session_id}")
def download_anonymized_pdf(session_id: str) -> FileResponse:
    _prune_sessions()
    # Consume the capability before streaming so overlapping requests cannot reuse it.
    session = SESSIONS.pop(session_id, None)
    if not session:
        raise HTTPException(status_code=404, detail="Anonymized document not found or expired.")
    if not session["pdf"].is_file():
        shutil.rmtree(session["directory"], ignore_errors=True)
        raise HTTPException(status_code=404, detail="Anonymized document not found or expired.")
    return FileResponse(
        session["pdf"],
        media_type="application/pdf",
        filename="document_anonymise.pdf",
        background=BackgroundTask(shutil.rmtree, session["directory"], ignore_errors=True),
    )


from trustextract_local.web_ui import router as web_ui_router  # noqa: E402

app.include_router(web_ui_router)
