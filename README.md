# TrustExtract

TrustExtract reviews documents locally, masks sensitive spans, and sends only
the exact user-approved pseudonymized request to Gemini. The application
workflow is served by FastAPI and Jinja templates, with HTMX interactions.
**Mock Mode** runs synthetic examples without credentials. **Real Mode** uses a
loopback Local AI Companion for PDF analysis and the browser Firebase SDK for
cloud extraction.

## Setup

Use Git, Python 3.11–3.13, and Node 22.13+ on the Node 22 line or Node 24+.
Run the commands below from the repository root.

### Windows PowerShell

```powershell
python scripts/setup_local_ai.py
npm.cmd --prefix frontend ci
```

In terminal 1, run `python scripts/start_local_ai.py` and keep it open. In
terminal 2, run `npm.cmd --prefix frontend run dev` and open
`http://127.0.0.1:5173`. Real Mode also needs local model weights and Firebase
Web/App Check settings.

### Linux

```bash
python3 scripts/setup_local_ai.py
npm --prefix frontend ci
```

The frontend opens at `http://127.0.0.1:5173`. The Python modules use separate
virtual environments because both contain an `app` package and evaluation
code. See [Frontend setup](frontend/README.md),
[Cloud AI setup](cloud-ai/README.md), and
[Local AI Companion setup](local-ai/README.md).

To use Real Mode, start the Local AI Companion and enter `LOCAL_API_TOKEN` from
the ignored `local-ai/.env` in the pairing field. The token stays in page memory
and is sent only to the loopback companion. Model artifacts are excluded from
Git and verified against the checked in SHA-256 manifest when installed.

## Integration status

| Feature | Verified status |
|---|---|
| Mock Mode | Synthetic workflow and canned results are covered by Vitest. It makes no Local AI, Firebase, or Gemini requests. |
| Pairing transport | Frontend header transport and Local AI valid, invalid, absent-token, Host, and Origin cases are covered by tests. |
| Local PDF and NER | A real XLM-RoBERTa load and synthetic PDF inference smoke test run when local weights are installed. Scanned PDF OCR is not implemented. |
| Firebase AI Logic | Browser adapter and App Check behavior have mocked tests. Live App Check attestation and Gemini inference are not verified here. |
| Academic Cloud AI | Offline tests exercise its V1 API and pipeline. Live Gemini calls are separate from the browser workflow. |
| Authentication and persistence | Login and registration are demo screens. Firestore and Storage rules are present, but persistence is not part of the verified application flow. The local correspondence table remains in session memory; the IndexedDB vault is not implemented. |

The [approved V1 contract](shared/interface_contract_v1.md) defines the
five-field cloud request. Original text and the correspondence table are
returned from the loopback companion to the browser and remain local; they are
not included in Firebase AI Logic requests. User review reduces exposure but
does not prove that every sensitive value was detected. Reconstructed exports
can contain original values.

## Scientific evaluation

The frozen standalone Gemini benchmark used `gemini-3.5-flash-lite` on 60
synthetic pseudonymized documents. It reported **96.78% micro-F1**, **42/60
exact document matches**, and **319/319 expected pseudonym tokens preserved**.
These are historical standalone cloud-extraction results; they do not measure
Local AI detection, Firebase AI Logic, or end-to-end privacy. No evaluation
results were changed during the pairing work.

[Scientific report](cloud-ai/docs/cloud_ai_evaluation_report.md) ·
[Hackathon summary](cloud-ai/docs/hackathon_results_summary.md) ·
[Full JSON results](cloud-ai/benchmark-results/full.json) ·
[Full CSV results](cloud-ai/benchmark-results/full.csv)

## Architecture and demonstration

See [Architecture](docs/ARCHITECTURE.md) for the implemented Python/HTMX,
browser SDK, loopback, and academic-service boundaries. [Demo script](docs/DEMO.md) is designed for a
three-minute recording and marks live flows that still require setup or
verification.

## Origin and what's new

### Origin

This project is based on the submitted snapshot tagged
`v1-buildhybridai-submitted` (`be5fb57186118bace3162bc75aac28a0a8909801`).
The tag and its history are preserved.

### GenHacks work

Use this history range to identify the exact post-submission commits on the
current branch:

```powershell
git log v1-buildhybridai-submitted..karimak__
```

The working tree contains the HTMX/Jinja migration and Local AI pairing
integration. Live Firebase AI Logic still requires the user's Firebase Web and
App Check settings.

### Credits

| Contributor | Contributions |
|---|---|
| Hanane | Cloud AI extraction and standalone evaluation |
| Karima | Local AI and privacy; Local AI pairing integration |
| Shared work | Frontend integration and deployment preparation |

These credits follow the project task distribution and the changes recorded in
the post-submission history range above.

## License

Apache License 2.0. See [LICENSE](LICENSE).
