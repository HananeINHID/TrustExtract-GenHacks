"""In-memory review operations for the browser Privacy Lens."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

V1_TOKEN_RE = re.compile(r"\[[A-Z]+_[1-9][0-9]*\]")
ALLOWED_CATEGORIES = frozenset(
    {
        "AGE", "BUILDINGNUM", "CITY", "CREDITCARDNUMBER", "DATE",
        "DRIVERLICENSENUM", "EMAIL", "GENDER", "GIVENNAME", "IDCARDNUM",
        "PASSPORTNUM", "SEX", "SOCIALNUM", "STREET", "SURNAME", "TAXNUM",
        "TELEPHONENUM", "TITLE", "ZIPCODE", "COMPANY", "SALARY", "AMOUNT", "URL",
    }
)


class InvalidReview(ValueError):
    """The requested review edit cannot be applied safely."""


def render_review(text: str, spans: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate spans and derive placeholders, text, and a local mapping."""
    reserved = {match.group(0) for match in V1_TOKEN_RE.finditer(text)}
    ordered = sorted(spans, key=lambda item: (int(item["startOffset"]), int(item["endOffset"])))
    counters: dict[str, int] = defaultdict(int)
    values: dict[tuple[str, str], str] = {}
    mapping: dict[str, str] = {}
    entities: list[dict[str, Any]] = []
    pieces: list[str] = []
    cursor = 0
    seen_ids: set[str] = set()

    for span in ordered:
        start = span.get("startOffset")
        end = span.get("endOffset")
        category = span.get("category")
        identity = span.get("id")
        if (
            category not in ALLOWED_CATEGORIES
            or not isinstance(identity, str)
            or identity in seen_ids
            or not isinstance(start, int)
            or not isinstance(end, int)
            or start < cursor
            or end <= start
            or end > len(text)
        ):
            raise InvalidReview("Les segments doivent être valides, distincts et sans chevauchement.")
        if any(start < token.end() and token.start() < end for token in V1_TOKEN_RE.finditer(text)):
            raise InvalidReview("Un segment ne peut pas modifier un placeholder déjà présent.")
        seen_ids.add(identity)
        original = text[start:end]
        key = (category, original)
        token = values.get(key)
        if token is None:
            while True:
                counters[category] += 1
                token = f"[{category}_{counters[category]}]"
                if token not in reserved:
                    break
            values[key] = token
            mapping[token] = original
            reserved.add(token)
        pieces.extend((text[cursor:start], token))
        cursor = end
        entities.append({**span, "originalValue": original, "pseudonym": token})

    pieces.append(text[cursor:])
    return {"entities": entities, "mappingTable": mapping, "pseudonymizedText": "".join(pieces)}


def add_value(text: str, spans: list[dict[str, Any]], category: str, value: str) -> list[dict[str, Any]]:
    if category not in ALLOWED_CATEGORIES or not value:
        raise InvalidReview("Choisissez une catégorie et une valeur présente dans le texte.")
    updated = [dict(span) for span in spans]
    for start in range(len(text)):
        if not text.startswith(value, start):
            continue
        end = start + len(value)
        if any(
            int(span["startOffset"]) == start
            and int(span["endOffset"]) == end
            and span["category"] == category
            for span in spans
        ):
            continue
        updated.append(
            {
                "id": f"manual:{category}:{start}:{end}",
                "category": category,
                "startOffset": start,
                "endOffset": end,
                "source": "manual",
            }
        )
    if len(updated) == len(spans):
        raise InvalidReview("Aucune nouvelle occurrence exacte de cette valeur n'a été trouvée.")
    return updated


def mutate_spans(
    text: str,
    spans: list[dict[str, Any]],
    *,
    action: str,
    entity_id: str | None = None,
    category: str | None = None,
    value: str | None = None,
) -> dict[str, Any]:
    if action == "add":
        updated = add_value(text, spans, category or "", value or "")
    elif action == "remove":
        updated = [dict(span) for span in spans if span.get("id") != entity_id]
        if len(updated) == len(spans):
            raise InvalidReview("Cette entité n'existe plus dans la revue.")
    elif action == "reclassify":
        if category not in ALLOWED_CATEGORIES:
            raise InvalidReview("Catégorie inconnue.")
        updated = [
            {**span, "category": category, "source": "manual"}
            if span.get("id") == entity_id
            else dict(span)
            for span in spans
        ]
        if not any(span.get("id") == entity_id for span in spans):
            raise InvalidReview("Cette entité n'existe plus dans la revue.")
    else:
        raise InvalidReview("Action de revue inconnue.")
    return render_review(text, updated)


def build_v1_payload(review: dict[str, Any]) -> dict[str, str]:
    payload = {
        "schema_version": "1.0",
        "document_id": review["documentId"],
        "document_type": review["documentType"],
        "language": review["language"],
        "anonymized_text": review["pseudonymizedText"],
    }
    if (
        review.get("approval") != {"revision": review.get("revision"), "payload": payload}
        or not payload["anonymized_text"].strip()
        or review.get("documentType") not in {"employment_contract", "invoice", "cv"}
        or review.get("language") not in {"fr", "en"}
    ):
        raise InvalidReview("Le document doit être relu et approuvé à sa révision actuelle.")
    return payload
