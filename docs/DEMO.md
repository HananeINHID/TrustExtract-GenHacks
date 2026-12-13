# Three-minute demo script

**Target length: 2:50. Use synthetic data only.** The current checkout does not
contain the approved Local AI model weights, and live Firebase App Check and
Gemini inference have not been verified. Do not present either as a completed
live flow unless those prerequisites have been checked before recording.

## 0:00–0:20 — Project and privacy boundary

> TrustExtract reviews sensitive documents locally before cloud extraction.
> The browser shows the exact pseudonymized request, and Gemini receives it
> only after the user approves it. The original document and correspondence
> table stay on the local side.

Show the architecture diagram and point out the browser-to-loopback Local AI
boundary and the separate Firebase AI Logic call.

## 0:20–0:55 — Mock Mode

Select **Mock Mode**, open the built-in synthetic French contract or English CV,
and show the Privacy Lens. Point to the pseudonymized text and the exact V1
payload preview. Approve and show the canned structured result.

> This path is fully synthetic. It makes no request to the companion, Firebase,
> or Gemini, so it is useful for a safe UI demonstration.

Do not describe the fixture's precomputed entities as live model detections.

## 0:55–1:35 — Real Mode and local intake

Switch to **Real Mode**. Enter the pairing token in the password field without
showing its value. Select a synthetic PDF, document type, and language, then
start analysis.

> The browser sends the PDF and pairing header to the loopback companion. The
> companion checks Host, Origin, and the token, then applies the PDF size, page,
> and text limits before local processing.

**Only record a successful local analysis if the approved model artifacts are
installed, integrity-checked, loaded, and `/ready` returns ready.** Otherwise,
show the not-ready state and say that real local inference is unverified in
this checkout. Do not substitute Mock Mode output and label it as Real Mode.

## 1:35–2:05 — Privacy Lens and approval

On a successful synthetic Local AI run, review the protected text. Show that a
manual edit invalidates the previous approval, then approve the final preview.
Open the payload inspector and point out that it contains only the five V1
fields and no original text or correspondence table.

> Approval applies to this exact revision and payload. It is a user review step,
> not proof that every sensitive value was detected.

If local inference cannot run, show the synthetic Mock Mode preview instead and
state clearly that it is a separate simulated path.

## 2:05–2:35 — Gemini extraction and local reconstruction

If Firebase Web configuration and App Check are ready, submit the approved
synthetic payload through Firebase AI Logic and show the structured Gemini
result. Show the pseudonymized result first, then the optional reconstructed
view to demonstrate that mapping happens locally.

If live Firebase inference is unavailable, explain that the browser adapter is
covered by mocked tests and do not present a canned response as a live Gemini
result. The academic FastAPI service is a separate local evaluation path.

## 2:35–2:50 — Close

> Mock Mode is ready for a no-credentials walkthrough. Real Mode requires the
> local model artifacts and browser pairing; live cloud extraction also needs
> Firebase configuration and App Check. The frozen benchmark measures the
> separate academic cloud pipeline, not end-to-end privacy.

Keep the approved model license notice visible wherever model artifacts are
obtained or discussed. Never show real personal documents, `.env` files, token
values, or reconstructed real data in the recording.
