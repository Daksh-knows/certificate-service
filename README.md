# Certificate Generation Service

A production-ready, config-driven microservice that renders PDF certificates,
persists verification metadata, and serves the files — designed to be called by
the existing Next.js app and deployed on Google Cloud Run.

It is a clean-architecture redesign of the original
`certificate-generator/generate_certificates.py` script: rendering, storage and
verification are now independent, swappable layers, and certificate *wording /
layout is data* (JSON), not Python.

---

## Architecture at a glance

```
api  ->  services  ->  { renderer (pure) , storage (ABC) , verification (ABC) }
```

- **Renderer** — pure `(template, background, context) -> PDF bytes`. No I/O, no
  network, no hardcoded text. Driven entirely by `template.json`.
- **Storage** — `inline` (bytes back) / `local` (disk) / `gcs` (signed URL),
  selected by config.
- **Verification** — `memory` (dev/tests) / `firestore`, selected by config.
- **Config** — Pydantic Settings, env vars prefixed `CERT_`. No global mutable
  state.

See the design write-up (Phases 1–8) that accompanied this build for the full
rationale.

---

## Project layout

```
app/
  main.py                 FastAPI app factory
  config/settings.py      Pydantic Settings (all config)
  api/
    deps.py               composition root (DI) + API-key auth
    routes/               health, certificates, verification
  renderer/               engine (pure), layout models, fonts, template loader
  templates/              default/ corporate/ workshop/  (template.json + assets)
  services/               CertificateService, BulkService (orchestration)
  storage/                base + inline + local + gcs + factory
  verification/           base + memory + firestore + factory
  models/                 CertificateRecord (domain)
  schemas/                request/response (wire contract)
  utils/                  ids, text
tests/                    renderer / storage / api tests
Dockerfile  .env.example  requirements.txt
```

---

## Run locally

```bash
cd certificate-service
python -m venv .venv && source .venv/Scripts/activate   # Windows Git Bash
pip install -r requirements.txt

cp .env.example .env        # defaults: inline storage + in-memory verification
uvicorn app.main:app --reload --port 8080
```

Open http://localhost:8080/docs for interactive Swagger.

Run the tests:

```bash
pytest -q
```

---

## API

| Method | Path                 | Purpose                          |
|--------|----------------------|----------------------------------|
| POST   | `/generate`          | Generate one certificate         |
| POST   | `/generate/bulk`     | Generate many (optionally ZIP)   |
| GET    | `/verify/{id}`       | Verification lookup              |
| GET    | `/download/{id}`     | Direct PDF download (on-the-fly) |
| DELETE | `/delete/{id}`       | Delete record from database      |
| GET    | `/health`            | Liveness/readiness (no auth)     |

### Generate (inline)

```bash
curl -X POST localhost:8080/generate \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: <key-if-configured>' \
  -d '{
    "template": "default",
    "delivery": "inline",
    "data": {
      "student_name": "Alice Johnson",
      "course": "Generative AI",
      "university": "Sandip University",
      "date_range": "13th April 2026 to 18th April 2026",
      "collaborator": "Sixladders"
    }
  }'
```

Response contains `certificate_id`, `verification_url`, and `pdf_base64`
(inline) or `download_url` (when `delivery: "url"` with GCS/local storage).

### Bulk

```jsonc
POST /generate/bulk
{
  "template": "default",
  "delivery": "url",         // or "inline"
  "zip": true,
  "records": [
    { "data": { "student_name": "Alice", "course": "GenAI" } },
    { "data": { "student_name": "Bob",   "course": "GenAI" } }
  ]
}
```

`zip: true` returns one bundle (`zip_download_url` or `zip_base64`); `zip: false`
returns per-item URLs/base64. Per-record failures are isolated in `items[].error`.

### Custom variables

Any field not in the typed `data` block goes in `custom_vars` and becomes a
`{placeholder}` available to templates:

```json
{ "data": {"student_name":"Carol","course":"Kubernetes"},
  "custom_vars": {"organization":"Cloud Native Foundation"} }
```

### Custom Background Image

You can dynamically override the default template background image by sending a base64-encoded image string (`PNG` or `JPG`) in your API request:

```json
{
  "template": "default",
  "delivery": "inline",
  "data": {
    "student_name": "Dave Miller",
    "course": "React"
  },
  "custom_background_base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQ..."
}
```

For bulk requests, you can also override the background for specific individual records by passing `custom_background_base64` inside any `records` array item.

### Download

Fetch and download the actual generated PDF document directly as a file attachment. The service retrieves the metadata fields from the verification store and re-renders the exact PDF document on the fly:

```bash
curl -X GET localhost:8080/download/FF43983CF9AD \
  -H 'X-API-Key: <key-if-configured>' \
  -O -J # Downloads 'Certificate_Alice_Johnson.pdf' directly
```

### Delete

Permanently delete the certificate record from the database (e.g., Firestore):

```bash
curl -X DELETE localhost:8080/delete/FF43983CF9AD \
  -H 'X-API-Key: <key-if-configured>'
```

Response:
```json
{
  "success": true,
  "message": "Certificate deleted successfully."
}
```

---

## Templates

A template is a folder under `app/templates/<name>/` with `template.json`, a
background image, and fonts. Layout is fully declarative — change wording,
fonts, colors and positions **without touching Python**.

Element types: `text` (single line, letter spacing, `**inline bold**`,
`transform`), `paragraph` (word-wrapped, inline bold, `{placeholders}`),
`line` (rules). Positions are in **pixels relative to the background's native
resolution**, so you can measure them directly on the PNG.

Bundled examples:
- `default` — reproduces the original certificate wording.
- `corporate` — "Certificate of Achievement / for completing …" (Template A).
- `workshop` — "{name} / successfully completed / {course} / organized by …" (Template B).

> **Replace the background**: this build ships a generated placeholder at
> `app/templates/default/background.png` (the original desktop PNG wasn't
> present). Drop your real 2092×1449 PNG in its place — no code change needed.

---

## Configuration (env vars, prefix `CERT_`)

| Variable | Default | Notes |
|---|---|---|
| `CERT_API_KEY` | `""` | Shared key for `X-API-Key`; empty = disabled |
| `CERT_DEFAULT_TEMPLATE` | `default` | |
| `CERT_VERIFY_BASE_URL` | `https://ladder1.ai/verify/` | |
| `CERT_STORAGE_BACKEND` | `inline` | `inline` \| `local` \| `gcs` |
| `CERT_LOCAL_STORAGE_DIR` | `./generated` | |
| `CERT_GCS_BUCKET` / `CERT_GCS_PREFIX` | `""` / `certificates` | |
| `CERT_SIGNED_URL_EXPIRY_SECONDS` | `3600` | |
| `CERT_VERIFICATION_BACKEND` | `memory` | `memory` \| `firestore` |
| `CERT_GCP_PROJECT` | `""` | |
| `CERT_FIRESTORE_COLLECTION` | `certificates` | |
| `CERT_MAX_BULK_RECORDS` | `500` | |

Production example: `CERT_STORAGE_BACKEND=gcs`,
`CERT_VERIFICATION_BACKEND=firestore`.

---

## Deploy to Cloud Run

```bash
gcloud run deploy certificate-service \
  --source . \
  --region us-east1 \
  --service-account cert-service@PROJECT.iam.gserviceaccount.com \
  --no-allow-unauthenticated \
  --set-env-vars CERT_STORAGE_BACKEND=gcs,CERT_GCS_BUCKET=my-certs,CERT_VERIFICATION_BACKEND=firestore,CERT_GCP_PROJECT=PROJECT \
  --set-secrets CERT_API_KEY=cert-api-key:latest
```

### Service account roles

Grant the runtime SA:
- `roles/datastore.user` — Firestore read/write.
- `roles/storage.objectAdmin` on the bucket — upload objects.
- `roles/iam.serviceAccountTokenCreator` on **itself** — lets it sign V4 URLs
  without a key file (see `storage/gcs.py`).

### Auth between Next.js and the service

Two supported modes (can be combined):

1. **Shared API key** — store in Secret Manager, inject as `CERT_API_KEY`,
   send `X-API-Key` from Next.js.
2. **Cloud Run IAM (recommended)** — deploy `--no-allow-unauthenticated`, grant
   the Next.js SA `roles/run.invoker`, and have Next.js attach a Google-signed
   ID token:

```ts
// Next.js (server-side) — IAM-authenticated call
import { GoogleAuth } from "google-auth-library";
const auth = new GoogleAuth();
const url = process.env.CERT_SERVICE_URL!;         // the Cloud Run URL (audience)
const client = await auth.getIdTokenClient(url);
const res = await client.request({
  url: `${url}/generate`,
  method: "POST",
  headers: { "X-API-Key": process.env.CERT_API_KEY ?? "" },
  data: { template: "default", delivery: "url", data: { student_name, course } },
});
```

`/health` stays unauthenticated for Cloud Run probes.

---

## Migrating from the old script

| Old (`generate_certificates.py`) | New |
|---|---|
| Hardcoded `UNIVERSITY`, `DATE_RANGE`, colors | `custom_vars` / `data` + `template.json` |
| `generate_certificate()` with `drawString` calls | `renderer/engine.py` + declarative elements |
| Inline `firestore.set(...)` | `verification/firestore_repo.py` |
| CSV read + per-course ZIP + CLI | `POST /generate/bulk` (JSON in, ZIP out) |
| `verify_app/` Flask lookup | `GET /verify/{id}` |

CSV workflows move to the caller: parse the sheet in Next.js (or a small
adapter) and POST a `records[]` array to `/generate/bulk`.

## Future: background jobs

`BulkService.generate` is a pure function of `(request, deps)` with no
request-scoped state, so large bulk runs can be moved to Cloud Tasks / Pub-Sub
workers that call the same method and write results to GCS — no rewrite of the
rendering or persistence layers required.
```
