# API contracts

## Academic Cloud AI service

The standalone service in `cloud-ai/` exposes these routes:

| Method | Path | Response / behavior |
|---|---|---|
| GET | `/` | Service metadata |
| GET | `/health` | Process health; does not require Gemini configuration |
| GET | `/api/v1/models` | Gemini model listing when local HTTP Gemini routes are enabled and configured |
| POST | `/api/v1/extract` | Strict V1 extraction request; direct loopback only in enabled local environments |
| POST | `/api/v1/extract/legacy` | Internal compatibility route; disabled in production |

The V1 request contains exactly these five fields:

| Field | Constraint |
|---|---|
| `schema_version` | Exactly `"1.0"` |
| `document_id` | 1–256 characters; opaque identifier |
| `document_type` | `employment_contract`, `invoice`, or `cv` |
| `language` | `fr` or `en` |
| `anonymized_text` | 1–200,000 characters |

Unknown fields are rejected. The endpoint never accepts original text, entity
values, or the correspondence table. User review and approval happen in the
client; V1 does not serialize an approval flag. Schema validation cannot prove
that the text contains no residual sensitive information.

The V1 response contains `document_id`, `status`, `document_type`, recursive
JSON `extracted_fields`, `warnings`, and `inference_source`. Missing values
should be `null`; placeholders must be preserved. Validation errors do not echo
submitted values. Examples and the approved integration decisions are in
[`shared/`](../shared/).

The Gemini HTTP endpoints are restricted to direct loopback peers and hosts,
reject forwarding headers, and check browser Origin against the configured
allowlist. They are not a public API and do not provide caller authentication.

## Local AI Companion

The local companion exposes `GET /health`, `GET /ready`,
`POST /api/v1/anonymize`, and `GET /api/v1/download/{session_id}`. PDF upload
requires a trusted Origin and `X-TrustExtract-Local-Token`; Host validation,
pairing, request limits, and temporary download rules remain enforced by the
companion. See [`local-ai/README.md`](../local-ai/README.md).

The server-rendered application also exposes HTMX routes under `/ui/` for page
fragments, mock workflows, local upload/review edits, approval, approved-payload
retrieval, result validation, and exports. Real document operations require
the pairing header. These local routes are not part of the academic V1 cloud
API.

## Browser Firebase AI Logic flow

The web app does not proxy Gemini requests through the academic FastAPI service.
After explicit Privacy Lens approval, the browser sends the five-field V1
payload to Firebase AI Logic after obtaining Firebase App Check. The browser
validates the structured result and performs optional reconstruction locally.
Live Firebase behavior is not claimed by offline or mocked tests.
