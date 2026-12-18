# Verification

Evidence for what works. Only record a result after the test has actually been run;
anything not run is listed under "Not verified". Newest results first within each table.

## 1. Acceptance criteria
One row per core requirement from `DESIGN.md` section 6.

| ID | Requirement | Acceptance criterion | Verified by | Status |
|---|---|---|---|---|
| AC1 |  |  |  | not verified |

## 2. Test cases
Normal inputs, edge cases, invalid inputs and failure scenarios.

| ID | Type | Input | Expected | Actual | Result | Date / how run |
|---|---|---|---|---|---|---|
| T1 |  |  |  |  |  |  |

## 3. AI quality evaluation
How accurate, relevant, consistent and reliable the AI output is: a fixed set of questions
with known good answers, run against the real model.

| ID | Question / input | Expected (reference) | Actual (summary) | Judgement | Date |
|---|---|---|---|---|---|
| E1 |  |  |  |  |  |

## 4. Requirements coverage
| Requirement | Component | Status (done / partial / not done) | Evidence |
|---|---|---|---|
|  |  |  |  |

## 5. Platform checks (template, before the problem statement)

| ID | Check | Expected | Actual | Result | Date / how run |
|---|---|---|---|---|---|
| P1 | `pytest` in `backend/` (offline: health, API key, add/list/search documents, upload, chat reply, chat error keeps CORS headers) | all pass | 6 passed | pass | 2026-12-18, local |
| P2 | Cloud Run `GET /health` | `{"status":"ok"}` | `{"status":"ok"}` | pass | 2026-12-18, curl |
| P3 | CORS preflight to Cloud Run `/chat` from the Vercel origin | 200, origin allowed | 200, `access-control-allow-origin` = Vercel URL | pass | 2026-12-18, curl |
| P4 | CORS preflight from another origin (`https://example.com`) | rejected | 400 | pass | 2026-12-18, curl |
| P5 | Add a document, then search for it (local backend, real Neon + Qdrant, OpenAI embeddings) | 201; search returns it | 201; found | pass | 2026-12-18, script; test data deleted |
| P6 | Chat history saved per `thread_id` in Neon (placeholder model, no OpenAI call) | 2 turns → 4 messages | 4 messages | pass | 2026-12-18, script |
| P7 | Start with a Qdrant collection of the wrong vector size (384 vs 1536) | startup refuses with a clear error | `RuntimeError` naming both sizes | pass | 2026-12-18, script |
| P8 | Chat from the deployed Vercel app through Cloud Run to OpenAI | reply shown | reply shown | pass (reported by the user, not re-run by an agent) | 2026-12-18, manual |

## Not verified
- Behaviour under load, OpenAI rate limits or timeouts.
- `/chat/stream` through the deployed stack.
