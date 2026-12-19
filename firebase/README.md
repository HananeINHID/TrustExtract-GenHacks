# Firebase project and configuration

The project uses one shared Firebase project. This directory contains
configuration and security-rule templates; repository setup does not create or
change remote Firebase resources. The current document workflow uses Firebase
Hosting and Firebase AI Logic with App Check. Authentication screens are demo
pages, and document persistence through Firestore or Storage is not implemented.

## Services and local setup

1. In the [Firebase console](https://console.firebase.google.com/), create or
   select the shared project and grant the project team appropriate access.
2. Enable **Authentication** providers only if account authentication is being
   developed. The current application does not use Firebase Auth for sign-in.
3. Create a **Cloud Firestore** database. The rules in
   [`firestore.rules`](firestore.rules) are the repository's restrictive
   starting point; inspect and test them before deploying.
4. Enable **Cloud Storage** only if storage is needed. The rules in
   [`storage.rules`](storage.rules) allow only authenticated users to access
   their `users/{userId}/pseudonymized/**` path and deny all other paths.
5. Configure **Firebase AI Logic** with the Gemini Developer API and register
   the Web app. In **App Check**, verify the Firebase AI Logic enforcement
   status and that the registered Web app uses reCAPTCHA Enterprise. The
   browser obtains an App Check token before sending an approved V1 request.
   Firebase documents automatic AI Logic App Check enforcement beginning
   November 2, 2026. Check the console's current status instead of assuming a
   manual enforcement toggle is always required; follow the console if the
   project reports a different state. See [Firebase AI Logic App
   Check](https://firebase.google.com/docs/ai-logic/app-check).
6. Copy `frontend/.env.example` to the ignored `frontend/.env.local`. Fill in
   the Web app's public SDK settings and the public App Check site key. Keep
   standalone Gemini API keys, App Check debug tokens, and the companion pairing
   token out of Vite variables.
7. Copy [`.firebaserc.example`](../.firebaserc.example) to `.firebaserc` and
   replace `YOUR_FIREBASE_PROJECT_ID` with the intended project ID. The root
   `.gitignore` does not ignore `.firebaserc`: it contains project aliases, not
   credentials, and may be committed when it selects the team's shared
   project. Keep a personal project selection local and do not commit that
   override.
8. Install and authenticate the Firebase CLI (`npm install -g firebase-tools`,
   then `firebase login`) before using emulators or deploying.

The Firebase Web SDK settings and App Check debug procedure are documented in
[`docs/FIREBASE_SETUP.md`](../docs/FIREBASE_SETUP.md). Hosting serves the static
frontend shell from `frontend/dist`; the local Python companion renders the
Jinja pages and handles document processing. See
[`docs/DEPLOYMENT.md`](../docs/DEPLOYMENT.md) for Hosting deployment.

## Emulators

`firebase.json` configures the Emulator Suite for Auth (9099), Firestore (8080),
Storage (9199), Hosting (5000), and the Emulator UI (4000). Start the configured
emulators from the repository root with:

```sh
firebase emulators:start
```

The current app workflow does not connect its demo account pages or document
state to the Auth, Firestore, or Storage emulators. The configuration is ready
for local Firebase development when those integrations are implemented.

## Rules, data, and sensitive information

The rules in this repository enforce these intended boundaries:

- `users/{userId}` access is restricted to the signed-in owner.
- `documents/{documentId}` creation requires the signed-in owner,
  `privacy_review_status == "approved"`, and `contains_original_pii == false`.
  Reads and updates are owner-scoped; updates must keep the PII flag false.
- `extraction_results/{resultId}` are owner-scoped and require the owner,
  document ID, and status on creation.
- `audit_events/{eventId}` are owner-readable and append-only. Creation rejects
  `original_text`, `correspondence_table`, and `pii_values`; updates and deletes
  are denied.
- Storage access is limited to the authenticated owner's
  `users/{userId}/pseudonymized/**` path; all other paths are denied.

These rules are prepared configuration, not evidence of application persistence.
Never store original PDFs, raw text, personal values, correspondence mappings,
pairing tokens, API keys, or reconstructed exports in Firebase. The current
workflow keeps source text and its mapping in the local companion session and
exports results locally. The approved pseudonymized request is sent to Firebase
AI Logic only after review; context may still identify a person, so inspect the
payload before approval.

The rules do not scan document text, extracted fields, or uploaded file bytes
for PII. `contains_original_pii == false` is a value supplied by the writer,
not proof that a document was anonymized. Firestore rules check the stated
field and ownership conditions; Storage rules check authentication, ownership,
and the allowed path, not the contents of files stored there.

Deploy rules only after reviewing them against the intended project and data
model:

```sh
firebase deploy --only firestore:rules,storage:rules --project YOUR_FIREBASE_PROJECT_ID
```
