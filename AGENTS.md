# Agent guide

> **Small and finished beats ambitious.** Get each feature working end to end, deployed and
> demoable before starting the next. Propose cutting scope before adding it.

Hackathon prototype, one developer. Favour speed and simple code over abstraction.
Read this instead of exploring the whole repo, `DESIGN_DOC.md` for what the product is and
why it is built this way, and `ASSUMPTIONS.md` for how the problem statement is interpreted.

## Layout
- `backend/`: FastAPI, Python 3.12 (Docker) / 3.13 (local venv at `backend/.venv`)
  - `src/main.py`: app, CORS, startup: `init_db()`, `get_vectorstore()`, `open_checkpointer()`
  - `src/config.py`: all settings from env / `.env` (pydantic-settings). `load_dotenv()` also exports
    `.env` to `os.environ` so provider SDKs find `OPENAI_API_KEY` etc.
  - `src/db.py`: SQLAlchemy. Neon Postgres via psycopg 3, SQLite if `DATABASE_URL` is empty.
    Tables are made by `create_all` at startup. No migrations: it never alters existing tables.
  - `src/vectorstore.py`: Qdrant (in-memory if `QDRANT_URL` is empty), embeddings via LangChain
    `init_embeddings`. Creates the collection if missing; raises if its vector size doesn't match
    the embedding model; creates payload indexes (Qdrant Cloud can't filter unindexed fields).
  - `src/agents/chat.py`: LangChain `create_agent` with `TOOLS` (`search_documents`). Chat
    history via LangGraph `PostgresSaver` (in-memory without Postgres), keyed by `thread_id`.
  - `src/routes/`: `documents.py` (add, upload, list, search), `chat.py` (`/chat`, `/chat/stream`)
  - `src/auth.py`: optional `X-API-Key` check, active only if `APP_API_KEY` is set
  - `tests/`: pytest, fully offline (in-memory SQLite and Qdrant, fake embeddings)
  - `scripts/check_connections.py`: checks Neon and Qdrant from `.env`
  - `Dockerfile` listens on `$PORT` (Cloud Run) or 8000. `docker-compose.yml`, `Caddyfile`,
    `deploy/` are only for the alternative VM deploy.
- `hackathon-starter-kit/`: the organisers' starter kit for the problem statement (code,
  data, docs). Gitignored, so it is never committed, and search tools that respect
  `.gitignore` (ripgrep, Grep/Glob) skip it: list and read it by path. See the rule below.
- `frontend/`: Next.js 16, app router. One page, `app/page.tsx`, calls the backend at
  `NEXT_PUBLIC_API_URL`. Read `frontend/AGENTS.md` first: Next 16 differs from older versions.

## Commands
- Backend (from `backend/`): `.venv\Scripts\Activate.ps1`, then `uvicorn src.main:app --reload`; tests: `pytest`
- Frontend (from `frontend/`): `npm run dev`, `npm run build`, `npm run lint`

## Services and deploy
- Backend: Google Cloud Run (us-east5), built from `backend/Dockerfile` on every push to `main`.
  Its env vars are set in the Cloud Run console, not in the repo.
- Frontend: Vercel, root directory `frontend`, env var `NEXT_PUBLIC_API_URL`.
- Neon Postgres and Qdrant Cloud, both in AWS us-east-2. OpenAI: `gpt-5-mini` for chat and
  `text-embedding-3-small` (1536 dimensions) for embeddings.

## Rules
- **Record every major architecture decision in `DESIGN_DOC.md`**: a new service or
  dependency, a data model change, a model or framework switch, a change to how the agent
  works, a deploy change. Keep its 20 headings as they are and update the sections the
  decision affects: at least 12 (choice and why), 13 (what was rejected) and 14 (trade-offs),
  plus 9, 10 or 18 when the architecture, data flow or deployment changes.
  Don't go against a recorded decision without asking the user first.
- **The problem statement is ambiguous: record assumptions in `ASSUMPTIONS.md`.** When a
  requirement can be read more than one way, check that file first. If your reading isn't
  there, add a row (next ID, basis, impact if wrong, status `open`) and tell the user.
  If the choice changes what gets built, ask before building on it.
- **Starter kit (`hackathon-starter-kit/`) is read-only reference.** Never edit, move or
  delete it. Read its README first, then take only what the prototype needs: copy or adapt
  it into `backend/` or `frontend/`, fitting our stack and these rules, and say where each
  piece came from. Read any script in it before running it. When the kit contradicts our
  setup (e.g. another framework, database or model), ask the user before switching, then
  record the outcome in `DESIGN_DOC.md`. Ambiguities the kit resolves or raises go in
  `ASSUMPTIONS.md`.
- **Keep "How to use the system" in `README.md` current.** When a change adds, removes or
  changes something a user does (a page, button, endpoint, input format, error), update
  that section in the same change.
- Never commit, print or paste `.env` or any key. Use `backend/.env.example` for new settings.
- New embedding model means new vector size: set a new `QDRANT_COLLECTION` too.
- In routes, turn errors into `HTTPException` (see `routes/chat.py`). An unhandled exception
  returns a 500 without CORS headers, which the browser reports only as "Failed to fetch".
- Filtering Qdrant on a new payload field: add the field to the index list in `vectorstore.py`.
- Endpoints and the agent are sync (`def`). psycopg's async mode fails on Windows' default
  event loop, so keep them sync unless you change the checkpointer.
- New tools: add a `@tool` function to `TOOLS` in `agents/chat.py`.
- Run `pytest` before pushing: a push to `main` deploys.
