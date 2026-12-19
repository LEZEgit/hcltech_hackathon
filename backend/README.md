# Backend

FastAPI + Qdrant + OpenAI. Setup, usage and environment variables are in the
[main README](../README.md).

```
data/docs.json         the documentation articles
src/
  main.py              app setup, CORS, startup sync, /health
  config.py            all settings, read from the environment or .env
  auth.py              admin passcode, optional X-API-Key check
  rate_limit.py        calls per minute, per client and in total
  routes/ask.py        POST /ask and /ask/stream
  routes/documents.py  upload, list, read and delete PDFs (admin)
  qa/pipeline.py       (rewrite) -> retrieve -> judge -> generate, or abstain
  qa/llm.py            prompts, output schemas, the model calls
  knowledge_base.py    load, chunk and sync the built-in articles
  uploads.py           store, list and delete uploaded documents
  pdf.py               PDF to text, with limits
  vectorstore.py       Qdrant and embedding clients
scripts/evaluate.py    runs eval/questions.json against the real models
scripts/check_connections.py   checks the Qdrant settings
```

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Liveness, and whether the docs are loaded (no API key needed) |
| POST | `/ask` | `{"question", "history"?}` -> `{"status", "answer", "not_covered", "citations", "interpreted_as"}` |
| POST | `/ask/stream` | Same input; one JSON event per line: `stage`, `delta`, then `done` or `error` |
| GET, POST | `/documents` | List documents; upload a PDF (form field `file`). Needs `X-Admin-Passcode` |
| GET, DELETE | `/documents/{doc_id}` | Read the extracted text; delete. Needs `X-Admin-Passcode` |

## Deploy to Google Cloud Run (web console)

Cloud Run builds `backend/Dockerfile` from GitHub, runs it, and gives it an HTTPS URL.
It redeploys automatically on every push to `main`.

1. **Project**: console.cloud.google.com → create a project → attach a billing account.
2. **Cloud Run → Connect repository** (same form as "Deploy container" with
   "Continuously deploy from a repository" selected) → **Set up with Cloud Build**:
   - Provider GitHub → authorize → repository `hcltech_hackathon`
   - Branch `^main$`, Build type **Dockerfile**, Source location **`/backend/Dockerfile`**
   - Enable the APIs it asks for (Cloud Build, Artifact Registry, Cloud Run).
3. **Service settings**:
   - Name `hackathon-backend`, Region **us-east4 (Virginia)**, close to Qdrant in AWS us-east-2 (us-east5, Columbus, is closer if available).
   - Authentication: **Allow public access**
   - Billing: request-based. Scaling: min instances **0**, max **2**.
4. **Container(s) → Settings**: port **8080**, memory **1 GiB**, CPU **1**, request timeout 300 s.
5. **Container(s) → Variables & Secrets**: add these (values from your local `backend/.env`):

   | Name | Value |
   |---|---|
   | `QDRANT_URL` | Qdrant cluster URL |
   | `QDRANT_API_KEY` | Qdrant API key |
   | `OPENAI_API_KEY` | your OpenAI key |
   | `ADMIN_PASSCODE` | a long random value; without it, document upload is off |
   | `LLM_MODEL` | `openai:gpt-6-luna` |
   | `EMBEDDING_MODEL` | `openai:text-embedding-3-small` |
   | `CORS_ORIGINS` | `["*"]` for now; later `["https://<your-app>.vercel.app"]` |

   For the keys you can choose "Reference a secret" (Secret Manager) instead of plain values.
6. **Create**. The first build takes ~5 minutes. Then open `<service URL>/health` and `/docs`.

To change a variable later: Cloud Run → service → **Edit & deploy new revision**.
Logs: Cloud Run → service → **Logs**. For a live demo, set min instances to 1 to avoid
the ~10 s cold start, and back to 0 afterwards.

## Alternative: a VM (AWS EC2 or GCP Compute Engine)

Uses Docker Compose with Caddy for HTTPS (needs a domain, e.g. DuckDNS).

One-time:
1. Ubuntu 24.04 VM (2 GB RAM, 20 GB disk), static IP, firewall: SSH 22 from your IP, 80 and 443 from anywhere.
2. Point a DuckDNS subdomain at the static IP.
3. On the server: `git clone <repo-url> ~/app && bash ~/app/backend/deploy/server-setup.sh`, then log out and back in.
4. From your PC: `scp -i key.pem backend/.env ubuntu@<ip>:~/app/backend/.env`
5. On the server, in `~/app/backend/.env`: set `DOMAIN=<you>.duckdns.org` and `CORS_ORIGINS`.

Deploy and redeploy: `cd ~/app/backend && bash deploy/deploy.sh`. Logs: `docker compose logs -f api`.
