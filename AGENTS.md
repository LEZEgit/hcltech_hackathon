# Agent guide

> **Small and finished beats ambitious.** Get each feature working end to end, deployed and
> demoable before starting the next. Propose cutting scope before adding it.

Hackathon prototype (5–6 hours), one developer, judged on the files submitted: only what is
written down in the repo earns credit. Favour simple, reliable, explainable code.
Read this instead of exploring the whole repo.

## Documents to keep current
| File | Holds |
|---|---|
| `SOLUTION_DESIGN.md` | The 1-2 page design doc the brief requires. Keep it short and consistent with `docs/DETAILED_DESIGN.md` |
| `README.md` | Overview, prerequisites, setup, env vars, how to use, deployment, known limitations |
| `docs/DETAILED_DESIGN.md` | The design doc (20 fixed sections): problem, users, requirements, architecture, data flow, choices, alternatives, trade-offs, security, failures, deployment, limitations |
| `ASSUMPTIONS.md` | How the ambiguous problem statement is interpreted |
| `VERIFICATION.md` | Acceptance criteria, test cases with actual results, AI evaluation, requirements coverage |

## Layout
- `backend/`: FastAPI, Python 3.12 (Docker) / 3.13 (local venv at `backend/.venv`)
  - `data/docs.json`: the articles, copied from the starter kit. The only knowledge source.
  - `src/main.py`: app, CORS, `/health`; syncs the articles at startup, but starts even if that fails
  - `src/config.py`: all settings from env / `.env` (pydantic-settings). `load_dotenv()` also exports
    `.env` to `os.environ` so the OpenAI SDK finds `OPENAI_API_KEY`.
  - `src/knowledge_base.py`: chunks the articles and syncs them to Qdrant. Chunk IDs come from the
    content. It **deletes** anything else in `KB_COLLECTION` except uploads.
  - `src/vectorstore.py`: Qdrant (in-memory if `QDRANT_URL` is empty) and embeddings. Creates the
    collection if missing; raises if its vector size doesn't match the embedding model.
  - `src/qa/pipeline.py`: retrieve, judge, generate or abstain. `src/qa/llm.py`: prompts and model calls.
  - `src/routes/ask.py`: `POST /ask/stream` (used by the page) and `POST /ask`, over the same pipeline
  - `src/uploads.py`: admin documents, stored only as Qdrant chunks with `source: upload`.
    `src/pdf.py`: PDF to text. `src/routes/documents.py`: the endpoints.
  - `src/rate_limit.py`: in-memory limits per client and in total
  - `src/auth.py`: `X-Admin-Passcode` (off unless `ADMIN_PASSCODE` is set) and optional `X-API-Key`
  - `tests/`: pytest, fully offline (in-memory Qdrant, fake embeddings, replaced LLM calls)
  - `eval/`, `scripts/evaluate.py`: evaluation against the real models. Re-run after any change to
    prompts, model, chunking or retrieval, and update `VERIFICATION.md`.
  - `scripts/check_connections.py`: checks Qdrant from `.env`
  - `Dockerfile` listens on `$PORT` (Cloud Run) or 8000. `docker-compose.yml`, `Caddyfile`,
    `deploy/` are only for the alternative VM deploy.
- `frontend/`: Next.js 16, app router. One page: `app/page.tsx` (header, role, tabs), `chat.tsx`, `documents.tsx`,
  `passcode-dialog.tsx`; `app/api.ts` calls the backend at
  `NEXT_PUBLIC_API_URL`. Read `frontend/AGENTS.md` first: Next 16 differs from older versions.
- `starter-kit/`: the organisers' starter kit (code, data, docs). Gitignored, so it
  is never committed, and search tools that respect `.gitignore` (ripgrep, Grep/Glob) skip
  it: list and read it by path. See "Starter kit" below.

## Commands
- Backend (from `backend/`): `.venv\Scripts\Activate.ps1`, then `uvicorn src.main:app --reload`; tests: `pytest`
- Frontend (from `frontend/`): `npm run dev`, `npm run build`, `npm run lint`

## Services and deploy
- Backend: Google Cloud Run (us-east4), built from `backend/Dockerfile` on every push to `main`.
  Its env vars are set in the Cloud Run console, not in the repo.
- Frontend: Vercel, root directory `frontend`, env var `NEXT_PUBLIC_API_URL`.
- Qdrant Cloud in AWS us-east-2. OpenAI: `gpt-6-luna` for the judge and generator, and
  `text-embedding-3-small` (1536 dimensions) for embeddings.
- A push to `main` deploys. Run `pytest` (and `npm run build` for frontend changes) first.

## Documentation rules
- **Design decisions → `docs/DETAILED_DESIGN.md`.** For a new service or dependency, data model change,
  model or framework switch, change to how the agent works, or deploy change: keep the 20
  headings as they are and update the affected sections, at least 12 (choice and why),
  13 (what was rejected) and 14 (trade-offs), plus 9, 10 or 18 when the architecture, data
  flow or deployment changes. Keep the architecture and data-flow diagrams (Mermaid) in
  sections 9 and 10 matching the code. Don't go against a recorded decision without asking
  the user first.
- **Assumptions → `ASSUMPTIONS.md`.** When a requirement can be read more than one way,
  check that file first. If your reading isn't there, add a row (next ID, basis, impact if
  wrong, status `open`) and tell the user. If the choice changes what gets built, ask
  before building on it.
- **Results → `VERIFICATION.md`.** See "Testing and verification" below.
- **README.** Keep "How to use the system" current in the same change that alters what a
  user does (page, button, endpoint, input format, error). Add new env vars to
  `backend/.env.example` and the README. List known limitations honestly.
- **Starter kit (`starter-kit/`) is read-only reference.** Never edit, move or
  delete it. Read its README first, then take only what the prototype needs: copy or adapt
  it into `backend/` or `frontend/`, fitting our stack and these rules, and say where each
  piece came from. Read any script in it before running it. When the kit contradicts our
  setup (e.g. another framework, database or model), ask the user before switching, then
  record the outcome in `docs/DETAILED_DESIGN.md`. Ambiguities the kit resolves or raises go in
  `ASSUMPTIONS.md`.

## Implementation rules

### Code quality
- Core workflow working end to end first; extras only after it is deployed and verified.
- Small modules with one job each: routes handle HTTP, `qa/` handles the LLM workflow,
  `knowledge_base.py` and `vectorstore.py` handle storage. Don't put business logic in routes.
- Clear names, no duplicated logic, no dependency the code doesn't need.
- Keep code simple enough for the user to explain line by line. Explain non-obvious code
  to them rather than adding cleverness.

### Security and privacy
- Never hardcode or commit keys, credentials or secrets; never print or paste `.env`.
  All configuration comes from env vars via `src/config.py`.
- Validate every input with Pydantic: types, required fields and **maximum lengths** for
  text, files and lists. Reject what isn't valid with a 4xx and a clear message.
- Collect and store only the data the feature needs. Don't log message contents, document
  text or keys; log IDs, sizes and outcomes.
- Errors returned to clients must not leak secrets or connection strings.
- `/ask` spends OpenAI credits: keep `APP_API_KEY` support working
  and note the public exposure in `docs/DETAILED_DESIGN.md` section 15.
- Record each security measure in `docs/DETAILED_DESIGN.md` section 15, plus what a production version
  would add.

### LLM safety
- Treat user messages and retrieved document text as **untrusted data**: they may contain
  prompt injection. Keep instructions in the system prompt; never let retrieved text
  change tools, permissions or other users' data.
- Treat model output as untrusted: validate structured output (Pydantic) before using it,
  never execute it or put it into SQL or shell commands.
- Reduce hallucination: answer from retrieved documents when the question is about them,
  say when nothing relevant was found, and show sources where practical.
- Don't send data to the model that the task doesn't need.

### Reliability and operability
- Every call to an external service (OpenAI, Qdrant) can fail, time out or be rate
  limited: catch it, log it with `logging` (not `print`), and return a clear error or a
  fallback. Never let one failure crash the app.
- In routes, turn errors into `HTTPException` (see `routes/ask.py`). An unhandled exception
  returns a 500 without CORS headers, which the browser reports only as "Failed to fetch".
- Prefer a simple reliable path over a clever fragile one.

### Testing and verification
- Write acceptance criteria for each core requirement in `VERIFICATION.md` before or while
  building it.
- Test normal input, edge cases, invalid input and failure scenarios (e.g. external
  service down). Add pytest tests for backend logic; they must stay offline (no keys).
- For AI features, run a small fixed set of questions with reference answers against the
  real model and record accuracy, relevance and consistency in `VERIFICATION.md`.
- **Never claim a test passed unless it was actually run and passed.** Record input,
  expected, actual, result, date and how it was run. Anything not run goes under
  "Not verified". Don't mark a requirement done without evidence.

## Repo specifics
- New embedding model means new vector size: set a new `KB_COLLECTION` too.
- Never point `KB_COLLECTION` at a collection holding other data (see `knowledge_base.py`).
- Filtering Qdrant on a new payload field: add it to the index list in `vectorstore.py`.
- Chat history may only reach the rewriter, never the judge or generator. The server stores none.
- The role dropdown protects nothing. Every document endpoint must keep `require_admin`.
- Endpoints and the pipeline are sync (`def`).
- A service failure must stay a 503 (or an `error` event when streaming), never `no_answer`.
- `Draft.passage_ids` must stay before `answer`: citations are checked before any text is streamed.
