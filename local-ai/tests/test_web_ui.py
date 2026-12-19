from __future__ import annotations

import time

import pymupdf
import pytest
from fastapi.testclient import TestClient

from trustextract_local import api
from trustextract_local.config import DEFAULT_ALLOWED_ORIGINS
from trustextract_local.web_ui import _new_review

TOKEN = "test-local-pairing-token-which-is-long-enough"
ORIGIN = "http://127.0.0.1:5173"


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("LOCAL_API_TOKEN", TOKEN)
    return TestClient(api.app, base_url="http://127.0.0.1:8000")


def _headers(token: str = TOKEN, origin: str = ORIGIN) -> dict[str, str]:
    return {"Origin": origin, "X-TrustExtract-Local-Token": token}


def _seed_review(*, fixture: bool = False) -> dict:
    session_id = f"ui-test-{time.time_ns()}"
    review = _new_review(
        document_id=session_id,
        document_type="cv",
        language="en",
        text="Ada ada@example.test",
        spans=[{"id": "email", "category": "EMAIL", "startOffset": 4, "endOffset": 20, "source": "rule"}],
        origin="fixture" if fixture else "local",
    )
    review["sessionId"] = session_id
    api.SESSIONS[session_id] = {"created_at": time.time(), "directory": None, "pdf": None, "review": review}
    return review


def test_home_fragment_renders_without_model_and_marks_session_memory_only(
    client: TestClient, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(api.ner_model, "model", None)
    response = client.get("/ui/view/home")
    assert response.status_code == 200
    assert "Mock Mode" in response.text
    assert response.headers["cache-control"] == "no-store"
    assert client.get("/ready").status_code == 503


def test_history_lists_sessions_without_including_source_text(client: TestClient) -> None:
    _seed_review()
    response = client.get("/ui/view/history")
    assert response.status_code == 200
    assert "cv" in response.text
    assert "ada@example.test" not in response.text
    assert "restent uniquement en mémoire" in response.text


def test_mock_fixture_review_edit_approval_and_result_need_no_pairing(client: TestClient) -> None:
    created = client.post(
        "/ui/mock", headers={"Origin": ORIGIN},
        data={"fixture_id": "HYBRID_DEV_EN_CV_001"},
    )
    assert created.status_code == 200
    assert "alice.chen@gmail.com" in created.text
    review = next(item["review"] for item in api.SESSIONS.values() if item.get("review", {}).get("fixtureId") == "HYBRID_DEV_EN_CV_001")
    edit = client.post(
        "/ui/mock-edit", headers={"Origin": ORIGIN},
        data={"session_id": review["sessionId"], "revision": 0, "action": "remove", "entity_id": review["entities"][0]["id"]},
    )
    assert edit.status_code == 200
    assert "approbation précédente est annulée" in edit.text
    assert review["approval"] is None
    stale = client.post(
        "/ui/mock-extract", headers={"Origin": ORIGIN},
        data={"session_id": review["sessionId"], "revision": 0},
    )
    assert stale.status_code == 409
    approved = client.post(
        "/ui/mock-approve", headers={"Origin": ORIGIN},
        data={"session_id": review["sessionId"], "revision": 1, "confirmed": "yes"},
    )
    assert approved.status_code == 200
    result = client.post(
        "/ui/mock-extract", headers={"Origin": ORIGIN},
        data={"session_id": review["sessionId"], "revision": 1},
    )
    assert result.status_code == 200
    assert "Résultats" in result.text
    assert "aucun appel réseau" in result.text
    exported = client.get(f"/ui/mock-export/{review['sessionId']}?kind=reconstructed")
    assert exported.status_code == 200
    assert "alice.chen@gmail.com" in exported.text


def test_local_review_requires_pairing_and_exact_approval_before_payload(client: TestClient) -> None:
    review = _seed_review()
    payload_url = "/ui/approved-payload"
    form = {"session_id": review["sessionId"], "revision": "0"}
    absent = client.post(payload_url, headers={"Origin": ORIGIN}, data=form)
    assert absent.status_code == 401
    unapproved = client.post(payload_url, headers=_headers(), data=form)
    assert unapproved.status_code == 409

    approval = client.post(
        "/ui/approve", headers=_headers(),
        data={**form, "confirmed": "yes"},
    )
    assert approval.status_code == 200
    payload = client.post(payload_url, headers=_headers(), data=form)
    assert payload.status_code == 200
    assert set(payload.json()) == {"schema_version", "document_id", "document_type", "language", "anonymized_text"}
    assert "ada@example.test" not in payload.text


def test_result_exports_are_pairing_protected_and_reconstruction_is_local(client: TestClient) -> None:
    review = _seed_review()
    review["response"] = {
        "document_id": review["documentId"], "document_type": "cv", "status": "success",
        "extracted_fields": {"email": "[EMAIL_1]"}, "warnings": [],
        "inference_source": "firebase_ai_in_cloud",
    }
    review["reconstructed"] = {"email": "ada@example.test"}
    path = f"/ui/export/{review['sessionId']}"

    denied = client.get(f"{path}?kind=reconstructed", headers={"Origin": ORIGIN})
    assert denied.status_code == 401

    pseudonymized = client.get(f"{path}?kind=pseudonymized", headers=_headers())
    assert pseudonymized.status_code == 200
    assert "ada@example.test" not in pseudonymized.text
    assert pseudonymized.headers["content-disposition"].endswith('trustextract-pseudonymized.json"')

    reconstructed = client.get(f"{path}?kind=reconstructed", headers=_headers())
    assert reconstructed.status_code == 200
    assert reconstructed.json()["extracted_fields"]["email"] == "ada@example.test"
    assert reconstructed.headers["cache-control"] == "no-store"

    same_origin = client.get(f"{path}?kind=pseudonymized", headers={"X-TrustExtract-Local-Token": TOKEN})
    assert same_origin.status_code == 200


def test_real_edit_invalidates_approval_and_requires_current_revision(client: TestClient) -> None:
    review = _seed_review()
    approved = client.post(
        "/ui/approve", headers=_headers(),
        data={"session_id": review["sessionId"], "revision": 0, "confirmed": "yes"},
    )
    assert approved.status_code == 200
    edit = client.post(
        "/ui/edit", headers=_headers(),
        data={"session_id": review["sessionId"], "revision": 0, "action": "remove", "entity_id": "email"},
    )
    assert edit.status_code == 200
    assert review["revision"] == 1
    assert review["approval"] is None
    stale = client.post(
        "/ui/approved-payload", headers=_headers(),
        data={"session_id": review["sessionId"], "revision": 0},
    )
    assert stale.status_code == 409


def test_unauthorized_origin_and_host_cannot_read_or_mutate_review(client: TestClient) -> None:
    review = _seed_review()
    denied_origin = client.post(
        "/ui/approve", headers=_headers(origin="https://attacker.example"),
        data={"session_id": review["sessionId"], "revision": 0, "confirmed": "yes"},
    )
    assert denied_origin.status_code == 403
    untrusted = TestClient(api.app, base_url="http://attacker.example").post(
        "/ui/approved-payload", headers=_headers(),
        data={"session_id": review["sessionId"], "revision": 0},
    )
    assert untrusted.status_code == 400


def test_mock_and_edit_routes_reject_untrusted_origins(client: TestClient) -> None:
    denied = client.post(
        "/ui/mock", headers={"Origin": "https://attacker.example"},
        data={"fixture_id": "HYBRID_DEV_FR_CONTRACT_001"},
    )
    assert denied.status_code == 403


def test_ui_upload_requires_pairing_before_pdf_processing(client: TestClient) -> None:
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "Synthetic candidate ada@example.test")
    pdf = document.tobytes()
    document.close()
    response = client.post(
        "/ui/upload", headers={"Origin": ORIGIN},
        data={"document_type": "cv", "language": "en"},
        files={"file": ("sample.pdf", pdf, "application/pdf")},
    )
    assert response.status_code == 401


def test_allowed_origin_list_remains_explicit() -> None:
    assert "https://trustextract.web.app" in DEFAULT_ALLOWED_ORIGINS
    assert "https://trustextract.firebaseapp.com" in DEFAULT_ALLOWED_ORIGINS
    assert "http://127.0.0.1:5173" in DEFAULT_ALLOWED_ORIGINS
