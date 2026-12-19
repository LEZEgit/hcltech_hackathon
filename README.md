# Solstice Docs Q&A Assistant

Ask a question in plain English and get an answer from Solstice Learning's documentation,
with the source shown. If the docs don't cover it, the assistant says
"I don't have an answer for that" instead of guessing.

**Try it:** https://hcltech-hackathon-ebon.vercel.app (the first question after a quiet period is
slower). Uploading documents needs a passcode.

**Start with [`SOLUTION_DESIGN.md`](SOLUTION_DESIGN.md)**: the problem, approach and trade-offs in two pages.

Supporting documents, if you want more detail:

| Document | For |
|---|---|
| [`VERIFICATION.md`](VERIFICATION.md) | What was tested, with results |
| [`ASSUMPTIONS.md`](ASSUMPTIONS.md) | How we read the ambiguous parts of the brief |
| [`docs/DETAILED_DESIGN.md`](docs/DETAILED_DESIGN.md) | Full requirements, data flow, security and failure handling |

## How it works
1. The six built-in articles are split into chunks and stored in Qdrant when the backend starts.
   A knowledge base admin can add PDFs from the page.
2. A follow-up question is first rewritten so that it makes sense on its own. The question retrieves the five most similar chunks.
3. A **judge** model decides whether they answer all, part or none of the question. If none, the
   assistant abstains.
4. A **generator** model writes the answer from the approved chunks only.

```
backend/    FastAPI: /ask, /ask/stream, /documents, /health
  data/       the documentation articles
  src/qa/     the judge, the generator and the workflow
  eval/       evaluation questions and results
frontend/   Next.js app: chat and document upload
demo/       sample PDFs and a demo script
```

## Run it locally
You need Python 3.12 or 3.13, Node.js 20.9 or later, and an OpenAI API key. Qdrant Cloud is
optional: leave `QDRANT_URL` empty to use an in-memory store.

Backend (http://localhost:8000/docs):
```powershell
git clone https://github.com/LEZEgit/hcltech_hackathon.git
cd hcltech_hackathon\backend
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
python scripts/evaluate.py --runs 5      # all 37 article questions, 5 times each
python scripts/evaluate.py --runs 5 --uploads   # plus uploaded PDFs and injection attacks
python scripts/evaluate.py --runs 5 --followups # follow-up questions
pytest                                   # offline tests, no keys needed
```

Answers from a fresh clone on 2026-12-19:

| Question | Answer | Source |
|---|---|---|
| How do I reset my password? | Steps: 'Forgot password?', then the emailed reset link | Resetting Your Password |
| How long do I have to use a password reset link before it expires? | Password reset links expire after 15 minutes. | Resetting Your Password |
| What's the maximum number of rows I can export to CSV? | CSV exports are capped at 10,000 rows. | Exporting Reports to CSV |
| What are the API rate limits for the Growth plan? | Growth plans are limited to 60 requests per minute per API key. (...) | API Rate Limits |
| Can I connect Solstice to Salesforce? | I don't have an answer for that. | none |

## How to use the system
Open the web page, type a question (3 to 500 characters) and press **Enter**, or click an
example. Shift+Enter adds a line. The page shows what it is doing, then writes the answer out;
the square button stops it. Open a source to see the passage
the answer came from. You can ask follow-ups such as "And for Enterprise?": the page shows how it
understood them, using your last 3 questions. **New chat** or a reload clears the conversation.

**To manage documents,** choose **Knowledge Base Admin** at the top right and enter the passcode
(`ADMIN_PASSCODE`). In **Upload Documents** you can add a PDF (text, not scans; up to 10 MB and 50
pages), delete one, or choose **View text** to see exactly what the assistant can read, including
text that is invisible in the PDF. A new document is used from the next question on.

| You see | Meaning |
|---|---|
| "I don't have an answer for that." | The docs don't cover the question. Reword it or contact support |
| "This is only part of the answer." | The docs cover part of the question; the note says what is missing |
| "Too many requests." | More than 15 questions in a minute from your network, or 60 in total |
| "Document management is turned off." | The backend has no `ADMIN_PASSCODE` |
| "The assistant is temporarily unavailable." | OpenAI or Qdrant failed. The backend log has the error type |
| "Couldn't reach the assistant." | Backend down or starting, wrong `NEXT_PUBLIC_API_URL`, or the page's URL isn't in `CORS_ORIGINS` |
| "Invalid or missing X-API-Key" | The backend has `APP_API_KEY` set; set `NEXT_PUBLIC_API_KEY` to match |

Or call the API:
```bash
curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" \
  -d '{"question": "How long is a password reset link valid?"}'
```
It returns `status` (`answered`, `partial` or `no_answer`), `answer`, `not_covered`,
`citations` and `interpreted_as`. For a follow-up, also send `history`: up to 3 earlier
`{"question", "answer"}` pairs. `POST /ask/stream`
takes the same input and streams the answer as one JSON event per line.

**To change the built-in articles,** edit `backend/data/docs.json` and restart or redeploy. Only
changed passages are embedded again.

## Environment variables
Backend (`backend/.env`, or the Cloud Run console):

| Name | Required | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | yes | Embeddings and both model calls |
| `QDRANT_URL`, `QDRANT_API_KEY` | when deployed | Vector store; in memory if the URL is empty |
| `KB_COLLECTION` | no (`solstice-docs`) | Collection owned by the app. **Anything in it that is neither in `docs.json` nor uploaded is deleted** |
| `ADMIN_PASSCODE` | for uploads | Passcode for managing documents; upload is off without it |
| `LLM_MODEL` | no (`openai:gpt-6-luna`) | Judge and generator model |
| `EMBEDDING_MODEL` | no (`openai:text-embedding-3-small`) | If changed, also change `KB_COLLECTION` |
| `CORS_ORIGINS` | when deployed | JSON list of allowed web origins |
| `APP_API_KEY` | no | Requires an `X-API-Key` header |
| `ASK_LIMIT_PER_CLIENT`, `ASK_LIMIT_TOTAL`, `ADMIN_LIMIT_PER_CLIENT` | no (15, 60, 30) | Calls per minute, per backend instance |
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
- It is cautious: it sometimes labels a complete answer as partial.
- A vague question with no context may be answered by guessing what it refers to.
- Follow-ups use only the last 3 questions. No user accounts: all admins share one passcode.
- A false statement in an uploaded PDF is repeated as an answer. The assistant is tested against
  hidden instructions, but not immune to them.
- Scanned PDFs aren't supported, tables may come out garbled, and the original file isn't kept.
- Rate limits are counted per backend instance. The public endpoint spends OpenAI credit, so also
  set a spending cap.
- The evaluation is small (60 questions, written by us) and English only.
