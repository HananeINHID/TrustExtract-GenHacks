# Standalone Cloud AI setup

This guide covers the academic FastAPI service in `cloud-ai/`. The hosted
Python/HTMX workflow uses Firebase AI Logic for cloud extraction; this service
is a separate local development and evaluation path. The Local AI Companion
also defaults to port 8000, so stop one service or choose a different port
before starting both.

## Windows: create the environment

From the repository root, run in PowerShell:

```powershell
cd cloud-ai
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

The project accepts Python 3.11 or newer (`cloud-ai/pyproject.toml`); Python
3.12 is the version selected by this Windows example. If PowerShell blocks
activation, invoke the environment's interpreter directly as shown below.

## Configure the local Gemini credentials

There is no checked-in `cloud-ai/.env.example`. Create an untracked `cloud-ai/.env`
file locally with the values below. Keep the real API key private and out of
Vite variables, logs, source control, and screenshots.

```dotenv
GEMINI_API_KEY=replace_with_your_private_key
GEMINI_MODEL=
APP_ENV=development
CORS_ORIGINS=http://127.0.0.1:5173,http://localhost:5173
```

From the `cloud-ai` directory, check which models the key can access:

```powershell
.\.venv\Scripts\python.exe scripts\test_gemini_connection.py
```

The script lists accessible model names without printing the key. Set
`GEMINI_MODEL` to an exact listed name in `.env`, then run the script again to
make a small `generate_content` request. This makes a live Gemini request and
may consume API quota. Do not guess model IDs.

## Start the local development service

From `cloud-ai/`, with `APP_ENV=development` configured in `.env`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

The loopback-only development routes are disabled when `APP_ENV` is
`production` or unrecognized. `GET /health` does not require Gemini settings.
The Gemini HTTP endpoints are for direct local use and are not a public API;
do not put this service behind a public proxy or tunnel.

On Linux, from the repository root:

```bash
cd cloud-ai
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Create `cloud-ai/.env` with the same settings and start the API:

```bash
.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

## Docker

Build and run the standalone image from the `cloud-ai` directory:

```powershell
docker build -t trustextract-cloud-ai .
docker run --rm -p 127.0.0.1:8000:8000 --env-file .env -e APP_ENV=production trustextract-cloud-ai
```

The image defaults to `APP_ENV=production`, so the Gemini HTTP routes remain
disabled; the container is not a public extraction endpoint. The host port is
bound to loopback. For the development/testing API routes, use the local Python
environment above, which keeps requests on a direct loopback connection.

See the [Cloud AI README](../cloud-ai/README.md) for the V1 request contract,
runtime boundaries, offline tests, and benchmark commands.
