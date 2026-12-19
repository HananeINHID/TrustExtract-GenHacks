# Hackathon compliance — Google #BuildHybridAI 2026

References:

- https://firebase.google.com/docs/ai-logic/hybrid
- https://firebase.google.com/docs/ai-logic
- https://firebasehybridaihackathon.devpost.com/rules

## Implemented code and configuration

- Python/FastAPI local document workflow, Jinja templates, HTMX interactions,
  and browser Firebase AI Logic adapter
- Shared JSON contracts
- Firestore and Storage rule templates (application persistence is not implemented)
- App Check initialization pattern (debug token in development only)
- Explicit reviewed V1 egress guard; raw confidential text does not fall back
  to cloud inference
- `inferenceSource` handling (observability, not a security control)

## Not verified or not implemented in this checkout

- Live Firebase AI Logic inference and production App Check attestation
- Gemini Nano / Chrome Prompt API integration
- End-to-end hackathon demo on Firebase Hosting
- The approved Local AI model artifacts; real local NER inference remains unverified

## Manual configuration required

- Create the shared Firebase project
- Enable AI Logic and enforce App Check
- Register the web app and debug tokens

## Remaining submission work

- Resolve the web-track requirement with the organizers before representing
  this build as eligible.
- Confirm model redistribution rights and arrange authorized judge access to
  every artifact needed for a Real Mode run.
- Confirm participant eligibility, team membership and representative, and
  disclose pre-existing work as required.
- Obtain authorization for public repository visibility and complete the
  credential and private-data review before publishing.
- Prepare English testing instructions and an English or English-subtitled
  public demo of up to three minutes. Use synthetic documents and omit tokens,
  private URLs, and credentials from the recording.

The Chrome Prompt API/Nano entries below describe a possible future on-device
path. They are not wired into the current web workflow; local detection uses
the Python companion, while cloud extraction uses Firebase AI Logic.

## Future on-device path reference

- Chrome Desktop 139+ with `chrome://flags/#prompt-api-for-gemini-nano-multimodal-input`
- Call `initializeDeviceModel()` from a user gesture before on-device prompts

SDK functions used (Firebase JS v12.5+ / current docs):

- `getAI`, `GoogleAIBackend`, `getGenerativeModel`
- `InferenceMode.ONLY_ON_DEVICE` / `ONLY_IN_CLOUD`
- `initializeDeviceModel`
- `result.response.inferenceSource` (`ON_DEVICE` | `IN_CLOUD`)
