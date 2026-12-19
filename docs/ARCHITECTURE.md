# TrustExtract architecture

TrustExtract keeps PDF processing and identity reconstruction on the user's
device. The Local AI Companion is a Python FastAPI application that renders
Jinja templates; HTMX drives its document, review, and results interactions.
The small TypeScript entry point configures HTMX and calls Firebase AI Logic
from the browser. Gemini receives only the exact pseudonymized request that
the user reviews and approves.

## Implemented web flow

```mermaid
flowchart LR
  pdf[PDF selected in browser] -->|loopback + pairing token| companion[Local FastAPI Companion]
  companion -->|Jinja templates and HTMX fragments| ui[Python rendered interface]
  ui --> lens[Privacy Lens: edit and review]
  lens -->|explicit approval| guard[V1 egress guard]
  guard -->|5-field request + App Check| firebase[Firebase AI Logic]
  firebase --> gemini[Gemini]
  gemini -->|structured response| browser
  ui -->|optional local reconstruction| result[Results and export]
  cloud[Academic Cloud AI API and benchmark] -. separate academic path .-> gemini
```

1. FastAPI serves the Jinja interface. HTMX sends PDF uploads to the local
   companion; the browser validates the configured API URL as loopback.
2. The companion validates Host, Origin, pairing token, PDF type, upload size,
   page count, and extracted-text length. It extracts text with PyMuPDF and
   detects entities with the configured local model and rule-based logic.
3. The companion renders review fragments containing original text,
   pseudonymized text, detected spans, and the correspondence table. These stay
   in the local application session and are not sent to Firebase. It also
   creates a temporary pseudonymized PDF for a one-time local download.
4. HTMX submits Privacy Lens edits to Python. Each edit changes the revision
   and invalidates prior approval.
5. After approval, the TypeScript cloud adapter obtains Firebase App Check and
   sends exactly the V1 fields: `schema_version`, `document_id`,
   `document_type`, `language`, and `anonymized_text` to Firebase AI Logic.
6. The adapter validates the structured response and posts it to the local
   companion, which renders results and reconstructs placeholder values using
   the session mapping. Reconstruction is recursive over JSON values; keys and
   response metadata remain unchanged.

Mock Mode uses built-in synthetic fixtures and canned extraction responses. It
does not call the Local AI Companion, Firebase, or Gemini.

## Separate academic service

`cloud-ai/` is a separate FastAPI service used for offline contract and
extraction tests, standalone Gemini evaluation, and academic experimentation.
Its V1 route is `POST /api/v1/extract`; the Gemini HTTP routes are restricted to
direct loopback in approved local environments. This service is not the
frontend's Firebase AI Logic transport and does not receive the local
correspondence table.

The shared V1 contract and JSON schemas are in `shared/`. The contract remains
unchanged by the frontend pairing integration.

## Boundaries and implemented limitations

- FastAPI owns application routes, session state, privacy review, approvals,
  exports, PDF parsing, local NER, and reconstruction. Jinja renders pages and
  fragments; HTMX handles review and navigation interactions.
- TypeScript is limited to the HTMX bootstrap, loopback request safeguards,
  and Firebase AI Logic/App Check adapter. Firebase's supported Web SDK runs
  in the browser.
- The standalone academic Cloud AI API and evaluation pipeline are Python.
- The pairing token is entered in Real Mode, kept in page memory, and sent in
  `X-TrustExtract-Local-Token` only to the URL that passes the loopback check.
  It is cleared when switching to Mock Mode or leaving the upload page. It is
  not stored in browser storage or exposed as a `VITE_` variable.
- The companion keeps its existing Host, Origin, and constant-time token
  checks. CORS is an additional browser boundary, not authentication.
- The correspondence table and reconstructed values are session-only in the
  local companion. Durable database or browser vault persistence is not
  implemented.
- Firebase authentication, Firestore persistence, and Storage persistence are
  not part of the verified web workflow. The rules in `firebase/` are prepared
  configuration, not evidence that those flows are active.
- The Local AI model weights are external to this repository. Real NER
  inference remains `UNVERIFIED` until the approved model artifacts are
  installed and loaded.
- Firebase AI Logic is exercised by mocked frontend tests. Live Firebase
  attestation and live Gemini inference require valid project configuration
  and have not been verified in this checkout.

## Existing request and resource limits

The Local AI Companion accepts PDF uploads up to 20 MiB, with at most 100 pages
and 200,000 extracted characters. Temporary anonymized downloads expire after
30 minutes, after download, or on graceful shutdown. See
[`local-ai/README.md`](../local-ai/README.md) and
[`docs/SECURITY.md`](SECURITY.md) for setup and security details.
