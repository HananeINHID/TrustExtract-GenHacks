# Project overview

TrustExtract is a hybrid document-processing project. A loopback Python
FastAPI companion handles the application workflow, PDF parsing, local entity
detection, privacy review, and server-rendered Jinja templates. HTMX drives the
interface; a small browser TypeScript adapter calls Firebase AI Logic only
after approval of the V1 pseudonymized payload.

## Current web workflow

1. **Mock Mode:** built-in synthetic fixtures and canned responses exercise the
   UI without network requests or credentials.
2. **Real Mode intake:** the user pairs with the loopback Local AI Companion
   using a token held in page memory, then selects a PDF.
3. **Local processing:** the companion enforces Host, Origin, pairing, file
   size, page-count, and text-length checks; it parses the PDF and detects
   entities with the configured local model and rules.
4. **Privacy Lens:** Jinja renders the original and pseudonymized text locally.
   HTMX submits corrections; any edit invalidates prior approval.
5. **Cloud extraction:** after explicit approval, the browser adapter sends only the
   five V1 fields to Firebase AI Logic with App Check and validates Gemini's
   structured response.
6. **Optional reconstruction:** the browser can resolve placeholders from its
   in-memory mapping. Reconstructed exports may contain sensitive values.

The academic `cloud-ai/` FastAPI service and benchmark are a separate path for
standalone evaluation. They are not the browser's Firebase AI Logic transport.

## Scope and verification status

- Local PDF processing supports text-based PDFs. Scanned-only OCR is not
  implemented.
- The Local AI model artifacts are not included. Real NER inference is
  **UNVERIFIED — Inférence réelle non vérifiée.**
- Frontend Firebase AI Logic and App Check have mocked tests; live Firebase and
  Gemini behavior has not been verified in this checkout.
- Correspondence tables and original text remain in browser/application memory
  for the current session. Durable IndexedDB vault storage is not implemented.
- Firebase Auth, Firestore, and Storage flows are not part of the verified
  workflow. Current account pages are demo entry screens; Firebase rules are
  prepared configuration.

## Team responsibilities

- **Local AI and privacy:** `local-ai/`, local detection and preprocessing, and
  the browser's local privacy adapters.
- **Cloud AI and evaluation:** `cloud-ai/`, Gemini academic extraction,
  evaluation methodology, and frozen benchmark artifacts.
- **Shared work:** Python/HTMX application, browser Firebase integration,
  shared contracts, testing, documentation, and deployment preparation.

See [`docs/TASK_DISTRIBUTION.md`](TASK_DISTRIBUTION.md) for the project task
distribution and [`docs/ARCHITECTURE.md`](ARCHITECTURE.md) for the implemented
data boundaries.
