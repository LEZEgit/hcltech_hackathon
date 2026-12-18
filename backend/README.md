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

## Deploy to AWS EC2 (us-east-2, same region as Neon and Qdrant)

One-time:
1. Launch an Ubuntu 24.04 instance (`t3.small`, 20 GB disk) in **us-east-2** with a key pair (`.pem`).
   Security group: SSH 22 from My IP; HTTP 80 and HTTPS 443 from anywhere.
2. Allocate an **Elastic IP** and associate it with the instance.
3. Point a DuckDNS subdomain (duckdns.org) at the Elastic IP.
4. On the server: `git clone <repo-url> ~/app && bash ~/app/backend/deploy/server-setup.sh`, then log out and back in.
5. From your PC, copy the secrets: `scp -i key.pem backend/.env ubuntu@<elastic-ip>:~/app/backend/.env`
6. On the server, edit `~/app/backend/.env`: set `DOMAIN=<you>.duckdns.org` and `CORS_ORIGINS=["https://<your-app>.vercel.app"]`.

Deploy and redeploy (on the server, after pushing changes):
```bash
cd ~/app/backend && bash deploy/deploy.sh
```
Logs: `docker compose logs -f api`. After editing `.env`, run `deploy.sh` again.
