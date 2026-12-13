# TrustExtract architecture

TrustExtract keeps PDF processing and identity reconstruction on the user's
device. Gemini receives only the exact pseudonymized request that the user
reviews and approves in the browser.

## Implemented web flow

```mermaid
flowchart LR
  pdf[PDF selected in browser] -->|loopback + pairing token| companion[Local FastAPI Companion]
  companion -->|original text, spans, local map| browser[Browser memory]
  browser --> lens[Privacy Lens: edit and review]
  lens -->|explicit approval| guard[V1 egress guard]
  guard -->|5-field request + App Check| firebase[Firebase AI Logic]
  firebase --> gemini[Gemini]
  gemini -->|structured response| browser
  browser -->|optional local reconstruction| result[Results and export]
  cloud[Academic Cloud AI API and benchmark] -. separate academic path .-> gemini
```

1. The browser accepts PDF files for the Local AI Companion. It validates the
   configured API URL as loopback and sends the file to `POST /api/v1/anonymize`.
2. The companion validates Host, Origin, pairing token, PDF type, upload size,
   page count, and extracted-text length. It extracts text with PyMuPDF and
   detects entities with the configured local model and rule-based logic.
3. The response returns to the browser over loopback. Original text, spans, and
   the correspondence table are held in the current application session; they
   are not sent to Firebase. The companion also creates a temporary
   pseudonymized PDF for a one-time local download.
4. The Privacy Lens lets the user inspect and correct spans. Any edit changes
   the revision and invalidates the previous approval.
5. After approval, the browser egress guard permits exactly the V1 request
   fields: `schema_version`, `document_id`, `document_type`, `language`, and
   `anonymized_text`. Firebase App Check is obtained before Firebase AI Logic
   calls Gemini from the browser.
6. The browser validates the structured response and can reconstruct returned
   placeholder values locally. Reconstruction is recursive over JSON values;
   keys and response metadata remain unchanged.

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

- The browser UI, Privacy Lens, approval state, Firebase SDK, App Check, and
  local reconstruction remain in TypeScript because they run in the browser
  and handle interactive local state.
- PDF parsing, local NER, rule-based detection, and the academic Cloud AI API
  are Python responsibilities.
- No additional Python migration is justified by the current architecture:
  the remaining web responsibilities depend on browser SDKs, user review, and
  session-local privacy state. Moving those into Python would require a new
  server path for browser Firebase calls or move sensitive state out of the
  browser. Language share is not a useful target by itself.
- The pairing token is entered in Real Mode, kept in page memory, and sent in
  `X-TrustExtract-Local-Token` only to the URL that passes the loopback check.
  It is cleared when switching to Mock Mode or leaving the upload page. It is
  not stored in browser storage or exposed as a `VITE_` variable.
- The companion keeps its existing Host, Origin, and constant-time token
  checks. CORS is an additional browser boundary, not authentication.
- The correspondence table and reconstructed values are session-only in the
  current web application. `frontend/src/privacy/localVault.ts` is a stub;
  durable IndexedDB persistence is not implemented.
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
