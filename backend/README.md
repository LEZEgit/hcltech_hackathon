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
The first request that embeds text downloads the fastembed model (~100 MB).

Tests (offline, no keys needed): `pytest`

Or with Docker: `docker compose up --build`

## Deploy to AWS EC2

1. **Launch an instance**: Ubuntu 24.04, `t3.small` or larger, 20 GB disk, in the same AWS region as your Neon and Qdrant clusters.
2. **Security group**: SSH (22) from your IP only; HTTP (80) and HTTPS (443) from anywhere.
   Without a domain, open 8000 instead of 80/443.
3. **Elastic IP**: allocate one and associate it with the instance.
4. **Install Docker** (on the instance):
   ```bash
   curl -fsSL https://get.docker.com | sudo sh
   sudo usermod -aG docker $USER && newgrp docker
   ```
5. **Get the code and secrets**:
   ```bash
   git clone <your-repo-url> app && cd app/backend
   cp .env.example .env && nano .env
   ```
6. **Start it**:
   - With a domain (recommended; needed if your frontend is served over HTTPS):
     point an A record (or a free DuckDNS subdomain) at the Elastic IP, set `DOMAIN` in `.env`, then
     `docker compose --profile https up -d --build`
     → `https://<DOMAIN>/docs`
   - Without a domain: `docker compose up -d --build` → `http://<elastic-ip>:8000/docs`
7. **Redeploy** after pushing changes:
   ```bash
   git pull && docker compose --profile https up -d --build
   ```
   Logs: `docker compose logs -f api`
