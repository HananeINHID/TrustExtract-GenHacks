# TrustExtract

TrustExtract helps review PDF documents for sensitive information before
cloud extraction. The local companion parses the PDF, detects entities with
XLM-RoBERTa and complementary rules, pseudonymizes them, and reconstructs a
reviewable PDF. A person must review and approve the pseudonymized request
before cloud extraction. Only that approved request is sent through Firebase
AI Logic; original text and the correspondence table stay in the local
workflow.

**Mock Mode** runs synthetic examples without credentials. **Real Mode** uses
the loopback Local AI Companion for document processing and the browser
Firebase SDK for cloud extraction.

## Architecture

- **Frontend:** HTMX, TypeScript, and Vite; FastAPI/Jinja provides the local
  workflow fragments.
- **Local companion:** Python, FastAPI, and Uvicorn. The Windows distribution
  packages it with PyInstaller in `--onedir` format.
- **Local NER:** XLM-RoBERTa token classification using `model.safetensors`,
  executed locally on CPU, with complementary detection rules.
- **Cloud:** Firebase AI Logic guarded by Firebase App Check. Production uses
  reCAPTCHA Enterprise; local development can use a registered App Check
  debug token.

## Setup

Use Git, Python 3.11–3.13, and Node 22.13+ on the Node 22 line or Node 24+.
For Windows model loading, allow about 2.33 GiB of private process memory at
the observed server-mode peak. Keep at least 4 GiB of commit margin at launch
and at least 10 GiB free on `C:` so Windows can grow `pagefile.sys` if needed.
These are recommended operating conditions based on the Windows validation,
not a guarantee for every system.

Run the setup commands below from the repository root.

### Windows PowerShell

```powershell
python scripts/setup_local_ai.py
npm.cmd --prefix frontend ci
```

Install the approved model artifacts and build the Windows companion using
the instructions in [packaging/windows/README-BUILD.md](packaging/windows/README-BUILD.md).
Keep the complete `build/windows/dist/TrustExtract/` directory intact: it
contains `TrustExtract.exe`, `_internal/`, and the companion files. Do not
move or copy only the executable.

In PowerShell from the repository root, set a local pairing token of at least
32 characters and start the packaged companion on port 8000:

```powershell
$env:LOCAL_API_TOKEN = "<local-token-at-least-32-characters>"
& ".\build\windows\dist\TrustExtract\TrustExtract.exe" --companion
```

Keep the companion running. In a second terminal:

```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173`, enter the same local token in the pairing field,
and confirm the companion reports ready. The Vite proxy in
`frontend/vite.config.ts` targets `127.0.0.1:8000`.

### Firebase App Check in local development

Copy `frontend/.env.example` to `frontend/.env.local` and fill the Firebase
Web and App Check site-key settings from the authorized development project.
For local debug mode, set:

```dotenv
VITE_FIREBASE_APP_CHECK_DEBUG=true
```

Restart Vite on a loopback address. The browser SDK prints an App Check debug
token in the developer console; register it privately in the Firebase
console. Never add a real pairing token, Firebase debug token, or other
credential to this README or Git. Return the setting to `false` when debug
mode is no longer needed. Production App Check uses the registered
reCAPTCHA Enterprise site key, not the debug token.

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
| Local PDF and NER | The packaged Windows companion was manually validated end to end: model load, ready health state, and synthetic PDF pseudonymization. Scanned PDF OCR is not implemented. |
| Firebase AI Logic | The browser flow was manually validated with Firebase App Check and human approval in the configured Windows environment. Automated tests mock App Check and cloud inference. |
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
browser SDK, loopback, and academic-service boundaries. The
[Windows validation guide](packaging/windows/VALIDATION-WINDOWS.md) documents
the MemoryError diagnosis and the complete Windows validation procedure.
[Demo script](docs/DEMO.md) is designed for a three-minute recording and marks
live flows that still require setup or verification.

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
