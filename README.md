# Solstice Docs Q&A Assistant

Ask a question in plain English and get an answer from Solstice Learning's documentation,
with the source shown. If the docs don't cover it, the assistant says
"I don't have an answer for that" instead of guessing.

| Read | For |
|---|---|
| [`SOLUTION_DESIGN.md`](SOLUTION_DESIGN.md) | The problem, approach and trade-offs in brief |
| [`DESIGN.md`](DESIGN.md) | Detailed design, security, failure handling |
| [`VERIFICATION.md`](VERIFICATION.md) | What was tested, with results |
| [`ASSUMPTIONS.md`](ASSUMPTIONS.md) | How we read the ambiguous parts of the brief |

## How it works
1. The six articles are split into chunks and stored in Qdrant when the backend starts.
2. A question retrieves the five most similar chunks.
3. A **judge** model decides whether they are enough to answer. If not, the assistant abstains.
4. A **generator** model writes the answer from the approved chunks only.

```
backend/    FastAPI: POST /ask, POST /ask/stream, GET /health
  data/       the documentation articles
  src/qa/     the judge, the generator and the workflow
  eval/       evaluation questions and results
frontend/   Next.js chat page
```

## Run it locally
You need Python 3.12 or 3.13, Node.js 20.9 or later, and an OpenAI API key. Qdrant Cloud is
optional: leave `QDRANT_URL` empty to use an in-memory store.

Backend (http://localhost:8000/docs):
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env        # set OPENAI_API_KEY; set or empty QDRANT_URL
uvicorn src.main:app --reload
```

Frontend (http://localhost:3000), in a second terminal:
```powershell
cd frontend
npm install
copy .env.example .env.local
npm run dev
```

On macOS or Linux, use `source .venv/bin/activate` and `cp`.

## Answer the provided questions
From `backend/`, with the virtual environment active:
```powershell
python scripts/evaluate.py --supplied    # the 5 supplied questions, with answers
python scripts/evaluate.py --runs 5      # all 31 evaluation questions, 5 times each
pytest                                   # offline tests, no keys needed
```

## How to use the system
Open the web page, type a question (3 to 500 characters) and press **Enter**, or click an
example. Shift+Enter adds a line. The page shows what it is doing, then writes the answer out;
the square button stops it, and **New chat** clears the page. Open a source to see the passage
the answer came from. Ask one thing at a time: each question is answered on its own.

| You see | Meaning |
|---|---|
| "I don't have an answer for that." | The docs don't fully cover the question. Reword it or contact support |
| "The assistant is temporarily unavailable." | OpenAI or Qdrant failed. The backend log has the error type |
| "Couldn't reach the assistant." | Backend down or starting, wrong `NEXT_PUBLIC_API_URL`, or the page's URL isn't in `CORS_ORIGINS` |
| "Invalid or missing X-API-Key" | The backend has `APP_API_KEY` set; set `NEXT_PUBLIC_API_KEY` to match |

Or call the API:
```bash
curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" \
  -d '{"question": "How long is a password reset link valid?"}'
```
It returns `status` (`answered` or `no_answer`), `answer` and `citations`. `POST /ask/stream`
takes the same input and streams the answer as one JSON event per line.

**To change the documentation,** edit `backend/data/docs.json` and restart or redeploy. Only
changed passages are embedded again.

## Environment variables
Backend (`backend/.env`, or the Cloud Run console):

| Name | Required | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | yes | Embeddings and both model calls |
| `QDRANT_URL`, `QDRANT_API_KEY` | when deployed | Vector store; in memory if the URL is empty |
| `KB_COLLECTION` | no (`solstice-docs`) | Collection owned by the app. **Anything in it that isn't in `docs.json` is deleted** |
| `LLM_MODEL` | no (`openai:gpt-6-luna`) | Judge and generator model |
| `EMBEDDING_MODEL` | no (`openai:text-embedding-3-small`) | If changed, also change `KB_COLLECTION` |
| `CORS_ORIGINS` | when deployed | JSON list of allowed web origins |
| `APP_API_KEY` | no | Requires an `X-API-Key` header |
| `RETRIEVAL_K`, `REQUEST_TIMEOUT_SECONDS`, `MAX_RETRIES`, `LOG_LEVEL` | no | Tuning; defaults in `backend/src/config.py` |

Frontend (`frontend/.env.local`, or Vercel): `NEXT_PUBLIC_API_URL`, and `NEXT_PUBLIC_API_KEY`
only if the backend uses `APP_API_KEY`. Both are visible to visitors.

## Deployment
A push to `main` deploys both parts. Setup steps are in [`backend/README.md`](backend/README.md).

| | URL |
|---|---|
| Web app | https://hcltech-hackathon-ebon.vercel.app |
| Backend | https://hcltech-hackathon-git-29830570210.us-east4.run.app |

## Known limitations
- It prefers no answer to a doubtful one, so it sometimes abstains on a question the docs
  partly cover, such as "Do I get my money back if I cancel?"
- A question with several parts gets no answer if any part isn't covered.
- No follow-up questions, accounts or rate limiting. The public endpoint spends OpenAI credit,
  so set a spending cap.
- Articles can only be changed by editing a file and redeploying.
- The evaluation is small (31 questions, written by us) and English only.
