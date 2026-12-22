from __future__ import annotations

import pytest

from trustextract_local.privacy.review import InvalidReview, build_v1_payload, mutate_spans, render_review


def test_render_review_reuses_same_value_and_preserves_literal_tokens() -> None:
    text = "[EMAIL_1] Ada ada@example.test and ada@example.test"
    spans = [
        {"id": "a", "category": "EMAIL", "startOffset": 14, "endOffset": 30, "source": "rule"},
        {"id": "b", "category": "EMAIL", "startOffset": 35, "endOffset": 51, "source": "rule"},
    ]
    preview = render_review(text, spans)
    assert preview["entities"][0]["pseudonym"] == "[EMAIL_2]"
    assert preview["entities"][1]["pseudonym"] == "[EMAIL_2]"
    assert preview["mappingTable"] == {"[EMAIL_2]": "ada@example.test"}
    assert preview["pseudonymizedText"].startswith("[EMAIL_1]")


def test_render_review_uses_python_codepoint_offsets_for_non_bmp_text() -> None:
    text = "😀 Ada"
    span = {"id": "a", "category": "GIVENNAME", "startOffset": 2, "endOffset": 5, "source": "ner"}
    assert render_review(text, [span])["pseudonymizedText"] == "😀 [GIVENNAME_1]"


def test_render_review_rejects_overlapping_and_invalid_categories() -> None:
    text = "Ada Lovelace"
    first = {"id": "a", "category": "GIVENNAME", "startOffset": 0, "endOffset": 3, "source": "ner"}
    overlap = {"id": "b", "category": "SURNAME", "startOffset": 2, "endOffset": 8, "source": "ner"}
    with pytest.raises(InvalidReview):
        render_review(text, [first, overlap])
    with pytest.raises(InvalidReview):
        render_review(text, [{**first, "category": "UNKNOWN"}])


def test_every_review_edit_changes_revision_inputs_and_invalidates_payload() -> None:
    text = "Ada at ada@example.test"
    initial = render_review(text, [
        {"id": "name", "category": "GIVENNAME", "startOffset": 0, "endOffset": 3, "source": "ner"},
    ])
    edited = mutate_spans(text, initial["entities"], action="add", category="EMAIL", value="ada@example.test")
    review = {
        "documentId": "doc-1", "documentType": "cv", "language": "en",
        "pseudonymizedText": edited["pseudonymizedText"], "revision": 1,
        "approval": {"revision": 0, "payload": {}},
    }
    with pytest.raises(InvalidReview):
        build_v1_payload(review)
