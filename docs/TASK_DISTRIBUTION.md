# Team responsibilities and contributions

This document preserves the original division of work and records the later
Python/HTMX migration. It does not change the current architecture or imply
that every initially planned feature is implemented.

## Hanane Inhid — Cloud AI and information extraction

Primary workspace: `cloud-ai/`.

Original responsibilities:

- Compare Gemini models using the live model list; do not guess model IDs.
- Integrate the Gemini API through `google-genai`.
- Build the extraction pipeline, prompts, and document-type classification.
- Validate structured JSON against the shared extraction contracts.
- Evaluate extraction quality and maintain the academic benchmark.
- Develop the standalone FastAPI service and its Docker deployment.
- Do not train or host an open-source LLM as part of this workstream.

Current related responsibilities:

- Maintain the standalone Cloud AI API, Gemini integration, evaluation, and
  benchmark documentation.
- Coordinate changes to the shared V1 contract used by the browser Firebase
  adapter and the academic API.

## Karima — Local AI and privacy

Primary workspace: `local-ai/`.

Original responsibilities:

- Study NER approaches; prepare datasets and annotations.
- Fine-tune CamemBERT or XLM-RoBERTa and evaluate precision, recall, and F1.
- Extract text from local documents and investigate OCR for scanned documents.
- Detect sensitive entities and pseudonymize their values.
- Investigate optional quantization and local deployment.
- Build the local upload and anonymization interface.

OCR was an initial work item; scanned-PDF OCR is not implemented in the current
workflow. Current local processing supports text-based PDFs.

Current related responsibilities:

- Maintain the XLM-RoBERTa NER and rule-based privacy pipeline, PDF processing,
  review state, and local companion.
- Own the Python application routes, Jinja templates, and HTMX workflow for
  upload, privacy review, approval, results, and local exports.
- Keep original text and the correspondence mapping within the local session
  and enforce approval and revision checks before cloud extraction.

## Shared work and migration

The original shared work included the frontend shell, routing and design system,
Firebase Authentication/Firestore/Storage/AI Logic/App Check/Hosting, shared
contracts, documentation, CI, integration tests, and release preparation.

The later interface migration moved the document workflow from React pages and
contexts to Python/FastAPI routes, Jinja templates, and HTMX interactions. The
browser still uses TypeScript for HTMX setup and the Firebase Web SDK/App Check
adapter, because Firebase AI Logic runs through that SDK. This migration retains
the division between local detection/privacy and cloud extraction while
replacing the former React interface.

See the [contribution guide](CONTRIBUTING.md) for repository practices and the
[architecture guide](ARCHITECTURE.md) for the current data boundaries.
