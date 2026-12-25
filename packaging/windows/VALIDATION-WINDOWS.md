# Validation Windows 10/11 x64

Use a disposable, clean Windows VM without Python, Node.js or the source
repository. Keep a snapshot before installation. Record Windows version,
available RAM, installer SHA-256, test date and observed results.

1. Copy the installer and its checksum into the VM. Compare the checksum with
   `Get-FileHash -Algorithm SHA256 .\TrustExtract-Setup.exe`.
2. Run the installer, select a test directory, and verify the Start menu and
   desktop shortcuts.
3. Launch TrustExtract from the shortcut. Record the launch time and whether
   the browser opens. Check `http://127.0.0.1:8000/health` and
   `http://127.0.0.1:8000/ready` from the VM.
4. With Internet disconnected, use a synthetic PDF containing selectable text,
   for example a fictional invoice created in a local editor. Record whether
   the local preview and detected segments appear. Do not use personal files.
5. With an authorized production configuration available, have the designated
   reviewer validate the approval and remote extraction workflow. Record
   outcomes without copying document contents or credentials into the report.
6. Close the launcher with Ctrl+C. Start it again, then try opening a second
   shortcut while the first instance is running. Record the observed behavior.
7. Uninstall through Windows Settings. Confirm the application files and
   shortcuts are removed. Preserve any user-created files.
8. Restore the VM snapshot after collecting the results.

The installer does not include a pairing token or production cloud
configuration. Set a local token before starting the companion and enter the
same token in the browser pairing field for the real local workflow.

## Local model loading and end-to-end validation

### MemoryError diagnosis

The two recorded Windows failures occurred in the `xlm_roberta.load` stage.
Transformers raised `MemoryError` in
`transformers/core_model_loading.py:1464`, in `_materialize_copy`, while
materializing a tensor with `tensor = tensor[...]`. The failure is therefore
in tensor materialization/copying during `from_pretrained`, before the
application's subsequent `.to("cpu")` call. The exception is consistent with
insufficient commit headroom during a temporary allocation. At the time of
the isolated validation, `C:` had 2.73 GiB free, constraining possible
`pagefile.sys` growth and commit-limit expansion; the logs did not record the
exact failed allocation size or contemporaneous commit counters.

### Successful packaged companion validation

In a later manual Windows end-to-end run, with 23.34 GiB free on `C:` and
7.23 GiB commit margin before launch:

- `xlm_roberta.load` completed successfully, loading all 199 tensors in about
  2.3 seconds.
- `GET /health` returned HTTP 200 with `model_loaded: true`.
- `GET /ready` returned HTTP 200 with `status: ready` and
  `pairing_configured: true`.
- An authenticated synthetic PDF request to `POST /api/v1/anonymize` returned
  HTTP 200, detected and pseudonymized three synthetic entities
  (`GIVENNAME`, `SURNAME`, `EMAIL`), and returned a `downloadUrl`.
- The observed server-mode peak was about 2.33 GiB of private bytes.

These results confirm the packaged model and local PDF flow under the stated
conditions. They do not establish that the same load will succeed with a
smaller commit margin or less disk space.

Recommended Windows preconditions for repeatable runs:

- Keep at least 4 GiB of commit margin before launching the companion.
- Keep at least 10 GiB free on `C:` so Windows can grow `pagefile.sys` if
  required.
- Budget about 2.33 GiB of private process memory at the observed server-mode
  peak, in addition to the memory used by Windows and other applications.

### Run the installed distribution

In PowerShell, create a local token of at least 32 characters and launch the
installed companion launcher from the same session so it inherits the token:

```powershell
$env:LOCAL_API_TOKEN = [guid]::NewGuid().ToString("N")
& "$env:LOCALAPPDATA\Programs\TrustExtract\TrustExtract.exe"
```

The launcher starts the companion on `127.0.0.1:8000` and the bundled browser
workspace on `127.0.0.1:5173`. In the page's local pairing field, enter the
same token. The browser origin must be an allowed loopback origin, such as
`http://127.0.0.1:5173` or `http://localhost:5173`.

### Run the Vite frontend against the packaged companion on port 18765

Use two PowerShell windows. In the first, configure the token and start the
packaged companion in debug mode:

```powershell
$env:LOCAL_API_TOKEN = [guid]::NewGuid().ToString("N")
& ".\build\windows\diagnostic-service\dist\TrustExtract\TrustExtract.exe" --companion-debug --port 18765
```

Keep that window open. In the second PowerShell window, set the Vite API base
and start the frontend:

```powershell
$env:VITE_LOCAL_API_BASE_URL = "http://127.0.0.1:18765"
npm.cmd --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173`, enter the token from the first window in the
pairing field, and confirm the page reports the companion ready. Use a
synthetic PDF with selectable text, submit it, review the detected entities,
and download the pseudonymized PDF. The frontend sends the token in the
`X-TrustExtract-Local-Token` header for real local operations. The returned
one-time `downloadUrl` points to `/api/v1/download/{session_id}` and is opened
through the same local API base URL.

Do not paste the token or document contents into logs or this report.
