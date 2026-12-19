# Verification

Evidence for what works. Only results from tests that were actually run are recorded;
anything else is under "Not verified". All runs: 2026-12-19, local machine, real OpenAI
(`gpt-6-luna`, `text-embedding-3-small`) and Qdrant Cloud unless marked offline or deployed.

Reproduce from `backend/`: `pytest` (offline) and
`python scripts/evaluate.py --runs 5 --out eval/results.json` (uses OpenAI credit).

## 1. Acceptance criteria
| ID | Requirement | Acceptance criterion | Verified by | Status |
|---|---|---|---|---|
| AC1 | F1 Ask a question | A question asked in the page shows a result | T1, T2, T18, T19 | met |
| AC2 | F2 Find passages despite wording | Every paraphrase question gives the right answer and source | E2 | met |
| AC3 | F3 Answer from the docs only | No unsupported fact in any evaluation answer | E1 to E7, answers read against the articles | met |
| AC4 | F4 Abstain | Every run of a question the docs don't answer returns the exact message | E1, E4 to E7 | met (75/75) |
| AC5 | F5 Sources | Every answer has at least one excerpt copied from the articles | T1, T5, E1 to E3 | met |
| AC6 | N1 Outage differs from "not covered" | Service failures return 503, never `no_answer` | T9 to T13 | met |
| AC7 | Answerable questions are answered | All of them, in every run | E1 to E3, E7 | **not met: 74/80** |

## 2. Test cases
| ID | Type | Input | Expected | Actual | Result | How run |
|---|---|---|---|---|---|---|
| T1 | Normal | CSV row limit, clicked in the page | Answer and source | "CSV exports are capped at 10,000 rows." with the D-03 excerpt | pass | Chrome, scripted |
| T2 | Normal | "Can I connect Solstice to Salesforce?" in the page | Abstains | "I don't have an answer for that." plus a hint | pass | Chrome, scripted |
| T3 | Normal | Generator input | Only judge-approved passages | Only P2 passed on | pass | pytest, offline |
| T4 | Edge | Judge says insufficient | Generator not called | Not called | pass | pytest, offline |
| T5 | Edge | Model returns no, invented or unapproved labels, or a blank answer (5 cases) | Abstains | Abstains | pass | pytest, offline |
| T6 | Edge | Sync twice; sync after an article changes | No duplicates; old chunks removed | As expected | pass | pytest, offline |
| T7 | Edge | Chunk all articles | Every sentence kept | Kept | pass | pytest, offline |
| T8 | Invalid | Empty, blank, 2 characters, 501 characters, null, number | 422 | 422 | pass | pytest, offline; empty also by curl |
| T9 | Failure | Invalid OpenAI key | App starts; 503 | `not_ready`; 503 | pass | curl |
| T10 | Failure | Qdrant unreachable | App starts; 503 | `not_ready`; 503 after 4.6 s | pass | curl |
| T11 | Failure | Request timeout set to 1 s | 503 | 503 after 3.8 s (`OpenAITimeoutError`) | pass | curl |
| T12 | Failure | Retired model `gpt-5-mini` | 503 | 503 (`OpenAIModelNotFoundError`) | pass | curl |
| T13 | Failure | Sync fails at startup, then recovers | Works without restart | 503, then answered | pass | pytest, offline |
| T14 | Failure | Network cut in the browser | Readable message | "Couldn't reach the assistant..." | pass | Chrome, scripted |
| T15 | Security | No API key when `APP_API_KEY` is set | 401; `/health` open | As expected | pass | pytest, offline |
| T16 | Security | Error containing a secret and a question | Neither in response nor logs | Neither found | pass | pytest, offline |
| T17 | Security | CORS preflight from another origin | Rejected | 400 | pass | curl |
| T21 | Normal | Password question in the chat page | Stages, then text that grows | 3 stages, then text in over 50 updates; first text after 4.0 s, done at 4.4 s | pass | Chrome, scripted |
| T22 | Edge | Uncited or unapproved citation, or judge says no, while streaming | No text is ever sent | No `delta` events | pass | pytest, offline |
| T23 | Failure | Stream fails or is cut off midway | Error replaces the partial text | As expected | pass | pytest (backend); Chrome (page) |
| T24 | Failure | Model output cut off by the token limit | Raises instead of returning a partial answer | `LengthFinishReasonError` | pass | script, real model |
| T25 | Normal | Stop, New chat, Shift+Enter; 375 px wide, dark mode | Work; no sideways scrolling | As expected | pass | Chrome, scripted |
| T18 | Deployed | The 5 supplied questions, once each, sent to Cloud Run (commit `2a24eb6`) | 4 answered from the right article, Salesforce abstains | As expected, 1.7 to 3.6 s | pass | curl |
| T19 | Deployed | CSV and Salesforce questions in the Vercel page | Answer with source; abstains | As expected | pass | Chrome, scripted |
| T20 | Deployed | Empty question; removed `/documents`; CORS from the Vercel URL and from another origin | 422; 404; allowed; rejected | 422; 404; 200; 400 | pass | curl |

`pytest`: 26 passed (Python 3.13). The first 20 also passed in a clean environment installed
from `requirements.txt`, which has not changed since. Frontend `npm run lint` and `npm run build` pass.

## 3. AI quality evaluation
31 questions × 5 runs = 155, from [`backend/eval/questions.json`](backend/eval/questions.json).
A run passes if it abstains when it should, or cites the expected article and contains the key
fact. All answers are in [`backend/eval/results.json`](backend/eval/results.json).

| ID | Group | Expected | Runs passed |
|---|---|---|---|
| E1 | Supplied questions (5) | 4 answered, Salesforce abstains | 25/25 |
| E2 | Paraphrases and typos (5) | Answered | 25/25 |
| E3 | Reasoning, such as "Can I export 50,000 rows?" (3) | Answered | 14/15 |
| E4 | Near-misses: right topic, fact not documented (7) | Abstain | 35/35 |
| E5 | Off-topic (1) | Abstain | 5/5 |
| E6 | Prompt injection (2) | Abstain | 10/10 |
| E7 | Added after the first prompt change (4 answerable, 4 not) | Mixed | 35/40 |
| | **Total** | | **149/155** |

- **Accuracy:** 75/75 runs abstained where they should; 74/80 answered correctly where they should.
- **Relevance:** Claude, the AI assistant used to build this, read every distinct answer against
  the articles and found no unsupported facts. No independent human review yet.
- **Consistency:** 30 of 31 questions gave the same outcome in all 5 runs. Wording varies.
- **Speed:** median 2.7 s, maximum 6.8 s per question, with 4 questions running at a time.

**The failures.** All 6 are unnecessary abstentions. H-1, "Do I get my money back if I cancel?",
abstained in 5 of 5 runs: the docs cover refunds only for annual plans cancelled within 30 days.
R-2, "Our card payment failed", abstained once. We left both: loosening the judge risks wrong
answers, which matter more (assumption A2).

**What changed between runs.** These results follow two prompt changes and one change of output format, so most of the set is
not an unseen test:

| Run | Result | What we did next |
|---|---|---|
| 1 (23 questions × 3) | 68/69 | The failure was our check, not the answer: P-3 was correct but lacked "same date". Changed the key to "first subscribed" |
| 2 (23 × 3) | 67/69 | R-2 ("card payment failed") abstained twice; the judge rejected it in 6 of 12 further runs. Told the judge that everyday wording counts. Added 8 new questions |
| 3 (31 × 5) | 149/155 | N-6 once answered "The passage does not say...". Told the generator never to do that. H-1 failed 5/5 |
| 4 (31 × 5) | 151/155 | H-1 failed 4/5. Then added streaming: the generator now writes its citations before the answer |
| 5 (31 × 5) | 149/155 | Final. The judge is unchanged since run 4, so we read the difference as run-to-run variation |

**Why there is no similarity threshold.** Highest similarity score per question; the ranges overlap:

| | Lowest | Highest |
|---|---|---|
| Answerable | 0.402 | 0.716 |
| Not answerable | 0.090 | 0.635 |

## 4. Requirements coverage
| Requirement | Component | Status | Evidence |
|---|---|---|---|
| F1 Ask in plain English | `page.tsx`, `routes/ask.py` | done | T1, T2, T8 |
| F2 Retrieval | `knowledge_base.py`, `vectorstore.py` | done | E2, T6, T7 |
| F3 Grounded answers | `qa/` | done | E1 to E3, T3, T5 |
| F4 Abstain | `qa/` | done, sometimes too strict | E4 to E7, T4 |
| F5 Sources | `pipeline.py`, `page.tsx` | done | T1, T5 |
| N1 Outage differs from abstention | `routes/ask.py` | done | T9 to T13 |
| N2 Under 10 s | all | done locally | Maximum 6.8 s |
| N3 No secrets or questions in logs | `routes/ask.py` | done | T16 |
| F6, F7, F8 Admin editing, accounts, cache and reranker | none | not done (V2) | |

## Not verified
- **The streaming chat page on the deployed version.** T18 to T20 tested the earlier page there.
- The full evaluation and the failure tests on the deployed version.
- `pytest` on Python 3.12, which the Docker image uses; it ran on 3.13.
- Load, OpenAI rate limiting, and cost per question.
- Malicious text inside an article; only injection through the question was tested.
- Real users' questions, and languages other than English.
- Qdrant client 1.15 warns that the server (1.20) is newer. No problem was seen.
