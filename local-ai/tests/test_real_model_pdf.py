from __future__ import annotations

import re
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

from trustextract_local import api
from trustextract_local.config import load_settings

MODEL_PATH = load_settings().ner_model_path
MODEL_PRESENT = bool(MODEL_PATH and (MODEL_PATH / "model.safetensors").is_file())
pytestmark = pytest.mark.skipif(not MODEL_PRESENT, reason="Local XLM-RoBERTa artifacts are not installed")


def test_real_model_processes_a_synthetic_pdf(monkeypatch: pytest.MonkeyPatch) -> None:
    token = "real-model-integration-test-token"
    monkeypatch.setenv("LOCAL_API_TOKEN", token)
    document = pymupdf.open()
    document.new_page().insert_text(
        (72, 72), "Synthetic test CV. Contact: ada@example.test. Candidate: Ada Lovelace."
    )
    pdf = document.tobytes()
    document.close()

    with TestClient(api.app, base_url="http://127.0.0.1:8000") as client:
        assert client.get("/ready").status_code == 200
        existing_sessions = set(api.SESSIONS)
        response = client.post(
            "/ui/upload",
            headers={"Origin": "http://127.0.0.1:5173", "X-TrustExtract-Local-Token": token},
            data={"document_type": "cv", "language": "en"},
            files={"file": ("synthetic-cv.pdf", pdf, "application/pdf")},
        )
        assert response.status_code == 200, response.text
        new_session = next(iter(set(api.SESSIONS) - existing_sessions))
        session_id = api.SESSIONS[new_session]["review"]["sessionId"]
        approval = client.post(
            "/ui/approve",
            headers={"Origin": "http://127.0.0.1:5173", "X-TrustExtract-Local-Token": token},
            data={"session_id": session_id, "revision": 0, "confirmed": "yes"},
        )
        assert approval.status_code == 200, approval.text
        payload = client.post(
            "/ui/approved-payload",
            headers={"Origin": "http://127.0.0.1:5173", "X-TrustExtract-Local-Token": token},
            data={"session_id": session_id, "revision": 0},
        )

    assert response.status_code == 200, response.text
    assert "[EMAIL_1]" in response.text
    assert "ada@example.test" in response.text
    assert payload.status_code == 200, payload.text
    assert "ada@example.test" not in payload.json()["anonymized_text"]
    assert "[EMAIL_1]" in payload.json()["anonymized_text"]


def test_real_model_processes_pdf_across_tokenizer_overflow_windows(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    token = "real-model-overflow-integration-test-token"
    monkeypatch.setenv("LOCAL_API_TOKEN", token)
    document = pymupdf.open()
    for _ in range(6):
        page = document.new_page()
        lines = [
            "Synthetic employment history with sample department and neutral reference number 12345"
            for _ in range(10)
        ]
        page.insert_textbox(pymupdf.Rect(36, 36, 560, 760), "\n".join(lines), fontsize=10)
    document[0].insert_text((36, 730), "Contact: ada@example.test", fontsize=10)
    pdf = document.tobytes()
    document.close()

    with caplog.at_level("DEBUG", logger="trustextract.local.ner"):
        with TestClient(api.app, base_url="http://127.0.0.1:8000") as client:
            response = client.post(
                "/ui/upload",
                headers={"Origin": "http://127.0.0.1:5173", "X-TrustExtract-Local-Token": token},
                data={"document_type": "employment_contract", "language": "en"},
                files={"file": ("synthetic-long-document.pdf", pdf, "application/pdf")},
            )

    assert response.status_code == 200, response.text
    assert "[EMAIL_1]" in response.text
    assert "ner_tokenizer_encoded" in caplog.text
    assert re.search(r"windows=[2-9]\d* input_shape=\(\d+, 512\)", caplog.text)
    assert "synthetic employment history" not in caplog.text.lower()
    assert "ada@example.test" not in caplog.text
    assert token not in caplog.text
