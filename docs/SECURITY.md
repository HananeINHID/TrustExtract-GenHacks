# Security & Privacy Policy

TrustExtract is designed around **data minimization**, explicit user review,
and fail-closed handling when local processing or App Check is unavailable.
These controls reduce exposure; they do not guarantee that every sensitive
value is detected or that a reviewed document contains no residual PII.

---

## 1. Threat Model & Security Perimeter

The system differentiates between two trust perimeters:

1. **Local Security Perimeter (Trusted)**:
   - User device / workstation.
   - Holds the original PDF, source text, detected spans, and correspondence
     mapping in the Local AI Companion's in-memory session.
   - Runs local PDF parsing, rules, and the configured NER model. OCR is not
     implemented for scanned-only PDFs.

2. **Cloud Security Perimeter (Semi-Trusted / Untrusted for Raw PII)**:
   - Firebase AI Logic and Gemini receive the approved pseudonymized request.
   - Cloud Firestore and Firebase Storage.
   - Firestore and Storage rules are present, but the application does not
     currently persist document data there.

---

## 2. Mandatory Security Rules

### Secret Management
- **No Gemini API keys in the frontend**: The Gemini API key is strictly maintained on the backend in `cloud-ai/.env`. The frontend must never consume or expose Google Gen AI keys.
- **Git Exclusion**: `.env`, `.env.*`, `serviceAccount*.json`, `*-firebase-adminsdk-*.json`, `*.pem`, `*.key`, and App Check debug tokens are strictly excluded in `.gitignore`.
- Only sanitized `.env.example` templates may be committed.
- **Local companion pairing**: `LOCAL_API_TOKEN` stays in ignored `local-ai/.env`. In Real Mode the user enters it into a password field; the frontend keeps it in page memory and sends it as `X-TrustExtract-Local-Token` only to the loopback URL accepted by the adapter. It is not stored in browser storage, included in a URL, exposed as a `VITE_` variable, or written to logs. Switching to Mock Mode or leaving the upload page clears the in-memory value.

### Local Mapping Isolation
- Mapping tables and original text may be returned by the loopback companion to the browser, but must never be included in Firebase AI Logic requests or stored remotely.
- In the current web implementation, the mapping and source text are held in application memory for the session. The IndexedDB vault is not implemented; do not claim durable local persistence.
- Reconstructed results and reconstructed exports contain sensitive values and remain local user-controlled outputs.

### Egress Guard & Cloud Fallback Prohibition
- The browser cloud adapter in `frontend/src/ai/cloudInference.ts` checks the
  approved V1 payload before calling Firebase AI Logic. The Python companion
  supplies only the payload associated with the currently approved revision.
- If local companion processing or App Check fails, cloud extraction is not
  allowed to proceed. The current workflow does not use Gemini Nano or an
  automatic on-device-to-cloud fallback.

### Firestore Rules
- `contains_original_pii` must be explicitly set to `false`.
- `privacy_review_status` must be `"approved"`.
- Audit logs in `audit_events` strictly forbid sensitive keys (`original_text`, `correspondence_table`, `pii_values`) and disallow modifications (`allow update, delete: if false`).

These are prepared Firebase rule files. Firestore persistence is not part of the
verified web application flow, so the presence of rules does not mean that
documents are currently written to Firestore.

### App Check
- The browser initializes Firebase App Check with reCAPTCHA Enterprise before Firebase AI Logic calls. Frontend tests mock Firebase; live App Check attestation has not been verified in this checkout.
- Debug tokens are restricted to local developer machines and must never be committed.

### Local Companion Request Boundary
- The companion binds to loopback and retains its Host and Origin validation, upload limits, constant-time pairing-token comparison, temporary-file cleanup, and one-time download behavior.
- CORS is not authentication. A custom pairing header triggers browser preflight; the companion still checks the request Origin and Host before accepting the upload.
- Pairing protects the companion from unpaired requests but does not protect a token from same-origin script compromise or local process inspection. Never paste the token into an untrusted site, share it, or expose it in a screen recording.
- Real NER inference is `UNVERIFIED` until the approved model artifacts are installed and loaded. Live Gemini inference is also unverified until Firebase configuration and App Check are exercised with synthetic data.

---

## 3. Incident Response & Vulnerability Reporting

If sensitive data or unintended egress is detected:
1. Revoke exposed API keys immediately in Google Cloud Console.
2. Invalidate leaked tokens in Firebase Console.
3. Purge unauthorized Firestore documents and Storage objects.
4. Report findings to the team security lead.
