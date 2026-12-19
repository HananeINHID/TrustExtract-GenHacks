# Frontend

TrustExtract uses server-rendered Jinja fragments, HTMX, TypeScript, and Vite.
Mock Mode is the default and can run without Firebase configuration.

## Firebase Web SDK and App Check

1. From the frontend directory, copy `.env.example` to `.env.local` if it
   does not already exist. Git ignores `.env.local`.
2. Set `VITE_FIREBASE_API_KEY` to the Firebase Web API key for TrustExtract-Web.
   The other five Firebase Web app settings are prefilled for `trustextract`.
3. Set `VITE_FIREBASE_APP_CHECK_SITE_KEY` to the public reCAPTCHA Enterprise
   site key registered for TrustExtract-Web. Leave
   `VITE_FIREBASE_APP_CHECK_DEBUG=false` for normal use.

Vite exposes `VITE_` variables in the browser. Keep the standalone Gemini
Developer API key and all App Check tokens out of these variables.

Protected Firebase adapters should obtain their app with
`getFirebaseClients()` from `src/config/firebase.ts` before accessing Firebase
services. The function lazily initializes and caches the app and its
reCAPTCHA Enterprise App Check instance, with automatic token refresh.
Incomplete configuration blocks protected clients and leaves Mock Mode
available.

## Verify App Check locally

1. Set `VITE_FIREBASE_APP_CHECK_DEBUG=true` in `.env.local` and restart
   the dev server with `npm.cmd run dev`.
2. Open `http://127.0.0.1:5173` and run this in the browser DevTools console:

   ```js
   await (await import("/src/config/firebase.ts")).verifyFirebaseAppCheck()
   ```
3. Firebase logs a **registration debug token** in DevTools. In the Firebase
   console, open the `trustextract` project and go to **App Check → Apps →
   TrustExtract-Web → Manage debug tokens**. Register the generated value
   privately. The first probe may report failure until registration.
4. Reload on the same origin in the same browser profile and run the command
   again. Expect **Firebase App Check verification succeeded.** The probe
   forces an App Check exchange and returns a status message.
5. Set debug mode back to `false` and restart Vite when finished. Debug
   activation requires both Vite development mode and a loopback hostname.

[Firebase debug-provider guide](https://firebase.google.com/docs/app-check/web/debug-provider)
· [reCAPTCHA Enterprise guide](https://firebase.google.com/docs/app-check/web/recaptcha-enterprise-provider)

## Environment variables

| Variables | Purpose |
|---|---|
| `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_STORAGE_BUCKET`, `VITE_FIREBASE_MESSAGING_SENDER_ID`, `VITE_FIREBASE_APP_ID` | Public Web SDK configuration for TrustExtract-Web |
| `VITE_FIREBASE_APP_CHECK_SITE_KEY` | Public Enterprise site key |
| `VITE_FIREBASE_APP_CHECK_DEBUG` | Defaults to false. Enable only for development on a loopback origin. |
| `VITE_LOCAL_API_BASE_URL` | Loopback Local AI Companion, default `http://127.0.0.1:8000`. The previous `VITE_API_BASE_URL` is accepted as a fallback. |

Use `npm.cmd run dev` on Windows and `npm run dev` on Linux. See the
[repository setup](../README.md#setup) for the complete setup on both systems.

## Implemented integration

`src/htmx-main.ts` wires the Jinja fragment routes to the Local AI Companion.
In Real Mode, enter `LOCAL_API_TOKEN` from the ignored `local-ai/.env`; it stays
in page memory and is sent only in the pairing header to the loopback
companion. The API validates Host, Origin, and pairing for every real review
operation. Mock Mode clears the token and uses synthetic fixtures.

The local companion performs PDF parsing, XLM-RoBERTa NER, rule detection,
pseudonymization, and PDF reconstruction. Privacy Lens edits are bound to a
revision; each edit invalidates approval. Firebase AI Logic receives only the
approved five-field V1 request after App Check. Reconstruction runs locally.
The academic FastAPI Cloud AI service is a separate evaluation path.

Mock Mode uses synthetic fixtures and canned responses with no external
requests. Frontend tests mock local processing, Firebase, and App Check; they
do not verify live model inference or live Firebase services. The Local AI
model weights are not included in this checkout.


## Local checks

From the frontend directory:

```powershell
npm.cmd test
npm.cmd run typecheck
npm.cmd run build
```

```bash
npm test
npm run typecheck
npm run build
```

Vitest checks Firebase AI Logic payload and response handling with mocked SDK
calls. Local UI and PDF companion workflows use FastAPI tests; live App Check
and Firebase AI Logic calls are not performed by the suite.

## Known limitations

Session history and mapping data are in memory; the IndexedDB vault is not
implemented. Login and registration are demo entry screens. Hosted Real Mode
requires an installed, ready companion, a trusted origin, browser loopback
permission, and pairing. Live App Check and Gemini extraction remain
unverified in this checkout. The frontend locks the patched Node gRPC
dependency via an npm override.
