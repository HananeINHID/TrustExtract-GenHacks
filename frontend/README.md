# Frontend

TrustExtract is a React, TypeScript, and Vite application. Mock Mode is the
default and can run without Firebase configuration.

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

`src/main.tsx` provides the Local AI Companion adapter to `PipelineProvider`.
The adapter accepts PDF files, validates that the configured API URL is
loopback, and sends uploads to `POST /api/v1/anonymize`. In Real Mode, enter
`LOCAL_API_TOKEN` from the ignored `local-ai/.env` in the password field. The
token is kept in page memory, sent only in the pairing header to the loopback
companion, and cleared when returning to Mock Mode or leaving the upload page.
The local API still validates Host, Origin, and the token.

The frontend converts Python's entity offsets to the `SensitiveSpan` interface
using UTF-16 offsets. `reviewSpans.ts` generates the browser preview and
session mapping. The reducer binds approval to the exact request and session
revision; any edit invalidates approval. Firebase AI Logic receives only the
approved five-field V1 request after App Check. The browser validates the
structured result and can reconstruct placeholders locally. The academic
FastAPI Cloud AI service is a separate evaluation path.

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

Vitest exercises the React routes in jsdom with synthetic files, a stub Local
AI adapter, and mocked fetch and Firebase operations. The suite makes no
live Gemini or App Check exchanges.

## Known limitations

Session history and mapping data are in memory; the IndexedDB vault is not
implemented. Login and registration are demo entry screens. Hosted Real Mode
requires an installed, ready companion, a trusted origin, browser loopback
permission, and pairing. Live App Check and Gemini extraction remain
unverified in this checkout. The frontend locks the patched Node gRPC
dependency via an npm override.
