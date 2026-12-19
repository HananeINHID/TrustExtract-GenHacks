"""HTML/HTMX workflow backed by the local Python companion."""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field

from trustextract_local.privacy.review import (
    ALLOWED_CATEGORIES,
    InvalidReview,
    V1_TOKEN_RE,
    build_v1_payload,
    mutate_spans,
    render_review,
)

from . import api

router = APIRouter()
TEMPLATES = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))
SESSION_TTL_SECONDS = 30 * 60
MAX_RESULT_BYTES = 1_000_000

DOCUMENT_TYPES = {"employment_contract", "invoice", "cv"}
LANGUAGES = {"fr", "en"}
FIELD_KINDS: dict[str, dict[str, str]] = {
    "employment_contract": {
        "employee": "string", "employer": "string", "position": "string", "department": "string",
        "start_date": "date", "end_date": "date", "duration_months": "integer", "contract_type": "string",
        "gross_monthly_salary": "string", "currency": "string", "work_location": "string",
        "remote_work": "boolean", "trial_period_weeks": "integer", "weekly_hours": "number", "governing_law": "string",
    },
    "invoice": {
        "invoice_number": "string", "issue_date": "date", "due_date": "date", "issuer": "string", "recipient": "string",
        "total_amount_excl_tax": "string", "total_amount_incl_tax": "string", "tax_rate_percent": "number",
        "currency": "string", "service_description": "string", "payment_method": "string",
    },
    "cv": {
        "candidate": "string", "email": "string", "phone": "string", "location": "string", "current_title": "string",
        "total_experience_years": "number", "skills": "list", "languages": "list", "highest_degree": "string",
        "field_of_study": "string", "graduation_year": "year",
    },
}
EXPECTED_CATEGORIES = {
    "employee": {"GIVENNAME", "SURNAME", "TITLE"}, "candidate": {"GIVENNAME", "SURNAME", "TITLE"},
    "employer": {"COMPANY", "GIVENNAME", "SURNAME"}, "issuer": {"COMPANY", "GIVENNAME", "SURNAME"},
    "recipient": {"COMPANY", "GIVENNAME", "SURNAME"}, "gross_monthly_salary": {"AMOUNT", "SALARY"},
    "total_amount_excl_tax": {"AMOUNT", "SALARY"}, "total_amount_incl_tax": {"AMOUNT", "SALARY"},
    "email": {"EMAIL"}, "phone": {"TELEPHONENUM"}, "work_location": {"CITY", "STREET", "ZIPCODE"},
    "location": {"CITY", "STREET", "ZIPCODE"},
}


class ResultEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: str = Field(min_length=1, max_length=64)
    revision: int = Field(ge=0)
    response: dict[str, Any]


def _review(session_id: str) -> dict[str, Any]:
    api._prune_sessions()
    entry = api.SESSIONS.get(session_id)
    review = entry.get("review") if entry else None
    if not isinstance(review, dict):
        raise HTTPException(status_code=404, detail="Session de revue introuvable ou expirée.")
    return review


def _html(request: Request, template: str, **context: Any) -> HTMLResponse:
    return TEMPLATES.TemplateResponse(
        request=request,
        name=template,
        context=context,
        headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
    )


def _fragment(request: Request, name: str, **context: Any) -> HTMLResponse:
    return _html(request, f"fragments/{name}.html", **context)


def _review_context(review: dict[str, Any], message: str | None = None) -> dict[str, Any]:
    return {
        "review": review,
        "message": message,
        "categories": sorted(ALLOWED_CATEGORIES),
    }


def _new_review(
    *, document_id: str, document_type: str, language: str, text: str,
    spans: list[dict[str, Any]], origin: str, download_url: str | None = None,
    fixture_id: str | None = None,
) -> dict[str, Any]:
    preview = render_review(text, spans)
    return {
        "sessionId": str(uuid4()), "documentId": document_id,
        "documentType": document_type, "language": language,
        "originalText": text, **preview, "revision": 0, "approval": None,
        "origin": origin, "downloadUrl": download_url, "fixtureId": fixture_id,
        "response": None,
    }


def _codepoint_offset(text: str, utf16_offset: int) -> int:
    units = 0
    for index, character in enumerate(text):
        if units == utf16_offset:
            return index
        units += 2 if ord(character) > 0xFFFF else 1
        if units > utf16_offset:
            raise HTTPException(status_code=422, detail="L'API locale a retourné un segment invalide.")
    if units == utf16_offset:
        return len(text)
    raise HTTPException(status_code=422, detail="L'API locale a retourné un segment invalide.")


def _fixture(fixture_id: str) -> dict[str, Any]:
    fixtures = {
        "HYBRID_DEV_FR_CONTRACT_001": {
            "type": "employment_contract", "language": "fr",
            "text": (
                "CONTRAT DE TRAVAIL À DURÉE INDÉTERMINÉE\n\n"
                "Entre la société Dupont & Associés SAS, représentée par M. Jean-Marc Dupont, et\n"
                "Mme Sophie Martin, née le 12 mars 1988, demeurant au 7 rue des Lilas, 75011 Paris.\n\n"
                "Date d'entrée : 1er février 2024\nPoste : Responsable marketing senior\n"
                "Salaire brut mensuel : 4 200 € par mois\n"
                "Numéro de sécurité sociale : 2 88 03 75 014 042 17"
            ),
            "values": [
                ("COMPANY", "Dupont & Associés SAS"), ("GIVENNAME", "Jean-Marc"), ("SURNAME", "Dupont"),
                ("GIVENNAME", "Sophie"), ("SURNAME", "Martin"), ("DATE", "12 mars 1988"),
                ("STREET", "7 rue des Lilas"), ("ZIPCODE", "75011"), ("CITY", "Paris"),
                ("DATE", "1er février 2024"), ("SALARY", "4 200 €"), ("SOCIALNUM", "2 88 03 75 014 042 17"),
            ],
            "response": {
                "document_id": fixture_id, "status": "success", "document_type": "employment_contract",
                "extracted_fields": {
                    "employee": "[GIVENNAME_2] [SURNAME_2]", "employer": "[COMPANY_1]",
                    "start_date": "[DATE_2]", "position": "Responsable marketing senior",
                    "gross_monthly_salary": "[SALARY_1]", "work_location": "[STREET_1], [ZIPCODE_1] [CITY_1]",
                    "contract_type": "CDI",
                }, "warnings": [], "inference_source": None,
            },
        },
        "HYBRID_DEV_EN_CV_001": {
            "type": "cv", "language": "en",
            "text": (
                "CURRICULUM VITAE\n\nAlice Chen\nalice.chen@gmail.com | +1 (555) 234-5678\n"
                "15 Oak Avenue, San Francisco, CA 94102\n\nEDUCATION\n"
                "BSc Computer Science — Stanford University (2019)\n\nSKILLS\nPython, TypeScript, Machine Learning, NLP\n\n"
                "LANGUAGES\nEnglish (native), Mandarin (fluent), French (intermediate)"
            ),
            "values": [
                ("GIVENNAME", "Alice"), ("SURNAME", "Chen"), ("EMAIL", "alice.chen@gmail.com"),
                ("TELEPHONENUM", "+1 (555) 234-5678"), ("BUILDINGNUM", "15"), ("STREET", "Oak Avenue"),
                ("CITY", "San Francisco"), ("ZIPCODE", "94102"), ("DATE", "2019"),
            ],
            "response": {
                "document_id": fixture_id, "status": "success", "document_type": "cv",
                "extracted_fields": {
                    "candidate": "[GIVENNAME_1] [SURNAME_1]", "email": "[EMAIL_1]",
                    "phone": "[TELEPHONENUM_1]", "location": "[BUILDINGNUM_1] [STREET_1], [CITY_1], CA [ZIPCODE_1]",
                    "skills": ["Python", "TypeScript", "Machine Learning", "NLP"],
                    "languages": ["English (native)", "Mandarin (fluent)", "French (intermediate)"],
                }, "warnings": [], "inference_source": None,
            },
        },
    }
    data = fixtures.get(fixture_id)
    if data is None:
        raise HTTPException(status_code=404, detail="Exemple synthétique inconnu.")
    spans: list[dict[str, Any]] = []
    cursor = 0
    for index, (category, value) in enumerate(data["values"], start=1):
        start = data["text"].find(value, cursor)
        if start < 0:
            raise RuntimeError("Synthetic fixture span is inconsistent.")
        end = start + len(value)
        spans.append({"id": f"fixture-{index}", "category": category, "startOffset": start,
                      "endOffset": end, "source": "rule" if category in {"COMPANY", "SALARY", "AMOUNT", "EMAIL", "TELEPHONENUM"} else "ner"})
        cursor = end
    review = _new_review(
        document_id=fixture_id, document_type=data["type"], language=data["language"],
        text=data["text"], spans=spans, origin="fixture", fixture_id=fixture_id,
    )
    review["fixtureResponse"] = data["response"]
    return review


def _is_valid_scalar(value: Any, kind: str) -> bool:
    if value is None:
        return True
    if kind == "string" or kind == "date":
        return isinstance(value, str)
    if kind == "boolean":
        return isinstance(value, bool)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if kind == "year":
        return isinstance(value, str) or (isinstance(value, int) and 1900 <= value <= 2100)
    return False


def validate_result(response: dict[str, Any], review: dict[str, Any]) -> dict[str, Any]:
    if set(response) != {"status", "extracted_fields", "warnings", "document_id", "document_type", "inference_source"}:
        raise HTTPException(status_code=422, detail="Réponse d'extraction invalide.")
    if response["document_id"] != review["documentId"] or response["document_type"] != review["documentType"]:
        raise HTTPException(status_code=422, detail="La réponse ne correspond pas au document approuvé.")
    if response["status"] not in {"success", "partial"} or not isinstance(response["extracted_fields"], dict):
        raise HTTPException(status_code=422, detail="Réponse d'extraction invalide.")
    schema = FIELD_KINDS[review["documentType"]]
    fields = response["extracted_fields"]
    if not fields or any(key not in schema for key in fields):
        raise HTTPException(status_code=422, detail="La réponse contient des champs non autorisés.")

    source_tokens = set(V1_TOKEN_RE.findall(review["pseudonymizedText"]))
    safe_fields: dict[str, Any] = {}
    warnings = set(response["warnings"] if isinstance(response["warnings"], list) else [])
    for field, kind in schema.items():
        value = fields.get(field, [] if kind == "list" else None)
        if kind == "list":
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                raise HTTPException(status_code=422, detail="La réponse contient une liste invalide.")
            values = value
        else:
            if not _is_valid_scalar(value, kind):
                raise HTTPException(status_code=422, detail="La réponse contient une valeur de type invalide.")
            values = [value] if isinstance(value, str) else []

        cleaned: list[Any] = []
        for item in values:
            if not isinstance(item, str):
                cleaned.append(item)
                continue
            category_set = EXPECTED_CATEGORIES.get(field)
            tokens = V1_TOKEN_RE.findall(item)
            invalid = any(
                token not in source_tokens
                or (category_set is not None and token[1:token.index("_")] not in category_set)
                for token in tokens
            )
            if re.search(r"\b(?:PERSON|ORG|LOC|LOCATION|PHONE|ADDRESS|ID|IBAN)\s*_\s*\d+\b", item, re.I):
                invalid = True
            if invalid:
                warnings.add(f"PLACEHOLDER_REMOVED: Removed invalid placeholder from {field}.")
                if kind == "list":
                    continue
                cleaned = [None]
                break
            cleaned.append(item)
        safe_fields[field] = cleaned if kind == "list" else (cleaned[0] if cleaned else value)

    if all(value is None or value == [] for value in safe_fields.values()):
        warnings.add("EMPTY_EXTRACTION: No usable fields were extracted.")
    return {
        "document_id": review["documentId"], "document_type": review["documentType"],
        "status": "partial" if response["status"] == "partial" or warnings else "success",
        "extracted_fields": safe_fields, "warnings": sorted(warnings),
        "inference_source": "firebase_ai_in_cloud",
    }


def _reconstruct(value: Any, mapping: dict[str, str]) -> Any:
    if isinstance(value, str):
        return V1_TOKEN_RE.sub(lambda match: mapping.get(match.group(0), match.group(0)), value)
    if isinstance(value, list):
        return [_reconstruct(item, mapping) for item in value]
    if isinstance(value, dict):
        return {key: _reconstruct(item, mapping) for key, item in value.items()}
    return value


@router.get("/ui/view/{view}", response_class=HTMLResponse)
async def view(request: Request, view: str) -> HTMLResponse:
    titles = {
        "home": "TrustExtract", "dashboard": "Dashboard", "history": "History",
        "settings": "Settings", "login": "Sign in", "register": "Create account",
    }
    if view not in titles:
        raise HTTPException(status_code=404, detail="Page introuvable.")
    _, loaded = api._model_status()
    history = []
    if view == "history":
        for session_id, entry in api.SESSIONS.items():
            review = entry.get("review")
            if isinstance(review, dict):
                history.append({
                    "session_id": session_id,
                    "document_type": review["documentType"],
                    "language": review["language"],
                    "revision": review["revision"],
                    "status": "terminée" if review.get("response") else (
                        "approuvée" if review.get("approval") else "à relire"
                    ),
                    "origin": review["origin"],
                })
    return _fragment(
        request, "page", view=view, title=titles[view], model_loaded=loaded,
        history=history,
    )


@router.post("/ui/mock", response_class=HTMLResponse)
async def mock_session(request: Request, fixture_id: str = Form(...)) -> HTMLResponse:
    review = _fixture(fixture_id)
    api.SESSIONS[review["sessionId"]] = {
        "created_at": time.time(), "directory": None, "review": review,
    }
    return _fragment(request, "review", **_review_context(review, "Exemple synthétique chargé en mode Mock."))


@router.post("/ui/upload", response_class=HTMLResponse)
async def upload(
    request: Request,
    file: UploadFile = File(...),
    document_type: str = Form(...),
    language: str = Form(...),
) -> HTMLResponse:
    if document_type not in DOCUMENT_TYPES or language not in LANGUAGES:
        raise HTTPException(status_code=422, detail="Type de document ou langue invalide.")
    result = await api._anonymize_upload(file)
    session_id = result["sessionId"]
    raw_spans = [
        {"id": f"local-{session_id}-{index}", "category": entity["category"],
         "startOffset": _codepoint_offset(result["originalText"], entity["startOffset"]),
         "endOffset": _codepoint_offset(result["originalText"], entity["endOffset"]), "source": "ner"}
        for index, entity in enumerate(result["entities"])
    ]
    review = _new_review(
        document_id=session_id, document_type=document_type, language=language,
        text=result["originalText"], spans=raw_spans, origin="local",
        download_url=result["downloadUrl"],
    )
    review["sessionId"] = session_id
    # Keep source text and mappings in process memory only; never return them in diagnostics.
    api.SESSIONS[session_id]["review"] = review
    return _fragment(request, "review", **_review_context(review, "Analyse locale terminée. Vérifiez et corrigez les segments."))


async def _edit_session(
    request: Request,
    session_id: str,
    revision: int,
    action: str,
    entity_id: str,
    category: str,
    value: str,
    *,
    mock_only: bool,
) -> HTMLResponse:
    review = _review(session_id)
    if mock_only and review["origin"] != "fixture":
        raise HTTPException(status_code=403, detail="Cette route est réservée aux exemples synthétiques.")
    if revision != review["revision"]:
        raise HTTPException(status_code=409, detail="La revue a changé. Rechargez la page avant de continuer.")
    try:
        updated = mutate_spans(
            review["originalText"], review["entities"], action=action,
            entity_id=entity_id or None, category=category or None, value=value or None,
        )
    except InvalidReview as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    review.update(updated)
    review["revision"] += 1
    review["approval"] = None
    review["response"] = None
    return _fragment(request, "review", **_review_context(review, "Modification enregistrée; l'approbation précédente est annulée."))


@router.post("/ui/edit", response_class=HTMLResponse)
async def edit(
    request: Request,
    session_id: str = Form(...), revision: int = Form(...), action: str = Form(...),
    entity_id: str = Form(""), category: str = Form(""), value: str = Form(""),
) -> HTMLResponse:
    return await _edit_session(request, session_id, revision, action, entity_id, category, value, mock_only=False)


@router.post("/ui/mock-edit", response_class=HTMLResponse)
async def mock_edit(
    request: Request,
    session_id: str = Form(...), revision: int = Form(...), action: str = Form(...),
    entity_id: str = Form(""), category: str = Form(""), value: str = Form(""),
) -> HTMLResponse:
    return await _edit_session(request, session_id, revision, action, entity_id, category, value, mock_only=True)


async def _approve_session(
    request: Request,
    session_id: str,
    revision: int,
    confirmed: str,
    *,
    mock_only: bool,
) -> HTMLResponse:
    review = _review(session_id)
    if mock_only and review["origin"] != "fixture":
        raise HTTPException(status_code=403, detail="Cette route est réservée aux exemples synthétiques.")
    if revision != review["revision"]:
        raise HTTPException(status_code=409, detail="La revue a changé; vérifiez à nouveau le document.")
    if confirmed != "yes":
        raise HTTPException(status_code=422, detail="Confirmez avoir relu l'aperçu pseudonymisé.")
    payload = {
        "schema_version": "1.0", "document_id": review["documentId"],
        "document_type": review["documentType"], "language": review["language"],
        "anonymized_text": review["pseudonymizedText"],
    }
    if not payload["anonymized_text"].strip():
        raise HTTPException(status_code=422, detail="Le contenu approuvé est vide.")
    if review["origin"] == "local" and review["originalText"] == review["pseudonymizedText"]:
        raise HTTPException(status_code=422, detail="Aucune donnée n'a été pseudonymisée; l'envoi cloud est bloqué.")
    review["approval"] = {"revision": revision, "payload": payload}
    return _fragment(request, "review", **_review_context(review, "Aperçu approuvé pour cette révision."))


@router.post("/ui/approve", response_class=HTMLResponse)
async def approve(
    request: Request,
    session_id: str = Form(...), revision: int = Form(...), confirmed: str = Form(""),
) -> HTMLResponse:
    return await _approve_session(request, session_id, revision, confirmed, mock_only=False)


@router.post("/ui/mock-approve", response_class=HTMLResponse)
async def mock_approve(
    request: Request,
    session_id: str = Form(...), revision: int = Form(...), confirmed: str = Form(""),
) -> HTMLResponse:
    return await _approve_session(request, session_id, revision, confirmed, mock_only=True)


@router.post("/ui/approved-payload")
async def approved_payload(session_id: str = Form(...), revision: int = Form(...)) -> JSONResponse:
    review = _review(session_id)
    if revision != review["revision"]:
        raise HTTPException(status_code=409, detail="L'approbation ne correspond plus à la revue actuelle.")
    try:
        payload = build_v1_payload(review)
    except InvalidReview as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return JSONResponse(payload)


@router.post("/ui/result")
async def extraction_result(request: Request) -> HTMLResponse:
    raw = await request.body()
    if len(raw) > MAX_RESULT_BYTES:
        raise HTTPException(status_code=413, detail="La réponse d'extraction est trop volumineuse.")
    try:
        envelope = ResultEnvelope.model_validate_json(raw)
    except Exception:
        raise HTTPException(status_code=422, detail="Réponse d'extraction invalide.") from None
    review = _review(envelope.session_id)
    if envelope.revision != review["revision"]:
        raise HTTPException(status_code=409, detail="La revue a changé pendant l'extraction.")
    try:
        payload = build_v1_payload(review)
    except InvalidReview as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    if envelope.response.get("document_id") != payload["document_id"]:
        raise HTTPException(status_code=422, detail="La réponse ne correspond pas au payload approuvé.")
    result = validate_result(envelope.response, review)
    review["response"] = result
    review["reconstructed"] = _reconstruct(result["extracted_fields"], review["mappingTable"])
    return _fragment(request, "results", **_review_context(review, "Extraction terminée."))


@router.get("/ui/export/{session_id}")
async def export_result(session_id: str, kind: str = "pseudonymized") -> JSONResponse:
    """Export result JSON locally; reconstructed personal data never leaves this process."""
    review = _review(session_id)
    return _export_response(review, kind)


@router.get("/ui/mock-export/{session_id}")
async def export_mock_result(session_id: str, kind: str = "pseudonymized") -> JSONResponse:
    """Export synthetic fixture output without requiring a real-mode pairing token."""
    review = _review(session_id)
    if review["origin"] != "fixture":
        raise HTTPException(status_code=403, detail="Cette route est réservée aux exemples synthétiques.")
    return _export_response(review, kind)


def _export_response(review: dict[str, Any], kind: str) -> JSONResponse:
    if not isinstance(review.get("response"), dict):
        raise HTTPException(status_code=409, detail="Aucun résultat n'est disponible pour cette session.")
    if kind == "pseudonymized":
        content = {
            "document_id": review["response"]["document_id"],
            "document_type": review["response"]["document_type"],
            "status": review["response"]["status"],
            "extracted_fields": review["response"]["extracted_fields"],
            "warnings": review["response"]["warnings"],
            "inference_source": review["response"]["inference_source"],
        }
    elif kind == "reconstructed":
        content = {
            "document_id": review["response"]["document_id"],
            "document_type": review["response"]["document_type"],
            "extracted_fields": review["reconstructed"],
        }
    else:
        raise HTTPException(status_code=422, detail="Type d'export inconnu.")
    return JSONResponse(
        content,
        headers={
            "Content-Disposition": f'attachment; filename="trustextract-{kind}.json"',
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
        },
    )


@router.post("/ui/mock-extract", response_class=HTMLResponse)
async def mock_extract(
    request: Request,
    session_id: str = Form(...),
    revision: int = Form(...),
) -> HTMLResponse:
    review = _review(session_id)
    if review["origin"] != "fixture" or not review.get("fixtureResponse"):
        raise HTTPException(status_code=403, detail="L'extraction Mock est réservée aux exemples synthétiques.")
    if revision != review["revision"]:
        raise HTTPException(status_code=409, detail="La revue a changé; approuvez-la à nouveau.")
    try:
        build_v1_payload(review)
    except InvalidReview as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    result = dict(review["fixtureResponse"])
    result["extracted_fields"] = _reconstruct(result["extracted_fields"], {
        entity["pseudonym"]: entity["originalValue"] for entity in review["entities"]
    })
    review["response"] = result
    review["reconstructed"] = result["extracted_fields"]
    return _fragment(request, "results", **_review_context(review, "Résultat synthétique; aucun appel réseau n'a été effectué."))
