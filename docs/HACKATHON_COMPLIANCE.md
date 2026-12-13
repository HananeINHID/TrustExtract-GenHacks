# Hackathon compliance — Google #BuildHybridAI 2026

References:

- https://firebase.google.com/docs/ai-logic/hybrid
- https://firebase.google.com/docs/ai-logic
- https://firebasehybridaihackathon.devpost.com/rules

## Implemented code and configuration

- Separate academic NER + FastAPI path and browser Firebase AI Logic adapter
- Shared JSON contracts
- Firestore and Storage rule templates (application persistence is not implemented)
- App Check initialization pattern (debug token in development only)
- Hybrid router that **does not** auto-fallback raw confidential text to cloud
- UI distinction between local and cloud processing
- `inferenceSource` audit hook (observability, not a security control)

## Not verified or not implemented in this checkout

- Live Firebase AI Logic inference and production App Check attestation
- Gemini Nano download / Chrome Prompt API user-activation flow in the UI
- Full on-device PII pipeline in the browser
- End-to-end hackathon demo on Firebase Hosting
- The approved Local AI model artifacts; real local NER inference remains unverified

## Manual configuration required

- Create the shared Firebase project
- Enable AI Logic and enforce App Check
- Register the web app and debug tokens

The Chrome Prompt API/Nano entries below describe a possible future on-device
path. They are not wired into the current web workflow; the active Local AI
path uses the Python companion, while cloud extraction uses Firebase AI Logic.

## Future on-device path reference

- Chrome Desktop 139+ with `chrome://flags/#prompt-api-for-gemini-nano-multimodal-input`
- Call `initializeDeviceModel()` from a user gesture before on-device prompts

SDK functions used (Firebase JS v12.5+ / current docs):

- `getAI`, `GoogleAIBackend`, `getGenerativeModel`
- `InferenceMode.ONLY_ON_DEVICE` / `ONLY_IN_CLOUD`
- `initializeDeviceModel`
- `result.response.inferenceSource` (`ON_DEVICE` | `IN_CLOUD`)
