# Hackathon FastAPI prototype

FastAPI + LangGraph agent + Qdrant (vectors) + Neon (Postgres).

```
src/
  main.py            app setup, CORS, startup (tables, Qdrant collection, checkpointer)
  config.py          all settings, read from .env
  db.py              SQLAlchemy engine (Neon or local SQLite) and the Document table
  vectorstore.py     Qdrant client, embeddings, LangChain vector store
  auth.py            optional X-API-Key check
  agents/chat.py     LangGraph agent with a search_documents tool
  routes/            HTTP endpoints
```

## Endpoints

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Liveness check (no API key needed) |
| POST | `/documents` | `{"title", "text"}`: chunk, embed and store in Qdrant |
| POST | `/documents/upload` | Upload a `.txt` / `.md` file |
| GET | `/documents` | List ingested documents |
| GET | `/documents/search?q=...` | Vector search |
| POST | `/chat` | `{"message", "thread_id"?}` → `{"thread_id", "reply"}` |
| POST | `/chat/stream` | Same, but streams the reply as plain text |

Reuse a `thread_id` to continue a conversation. History is stored in Neon (in memory without `DATABASE_URL`).

Interactive docs: `/docs`.

## Run locally

All commands run from this `backend/` folder.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then fill in the values
uvicorn src.main:app --reload
```

With an empty `DATABASE_URL` and `QDRANT_URL`, it runs fully locally (SQLite file + in-memory Qdrant).
Embeddings use OpenAI (`text-embedding-3-small`, 1536 dimensions), so OPENAI_API_KEY is needed even for documents.

Tests (offline, no keys needed): `pytest`

Or with Docker: `docker compose up --build`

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
   - Name `hackathon-backend`, Region **us-east4 (Virginia)**, close to Neon and Qdrant in AWS us-east-2 (us-east5, Columbus, is closer if available).
   - Authentication: **Allow public access**
   - Billing: request-based. Scaling: min instances **0**, max **2**.
4. **Container(s) → Settings**: port **8080**, memory **1 GiB**, CPU **1**, request timeout 300 s.
5. **Container(s) → Variables & Secrets**: add these (values from your local `backend/.env`):

   | Name | Value |
   |---|---|
   | `DATABASE_URL` | Neon pooled connection string |
   | `QDRANT_URL` | Qdrant cluster URL |
   | `QDRANT_API_KEY` | Qdrant API key |
   | `QDRANT_COLLECTION` | `deployment-test-openai` |
   | `OPENAI_API_KEY` | your OpenAI key |
   | `LLM_MODEL` | `openai:gpt-5-mini` |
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
