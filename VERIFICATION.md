# Verification

Evidence for what works. Only results from tests that were actually run are recorded;
anything else is under "Not verified". All runs: 2026-12-19, local machine, real OpenAI
(`gpt-6-luna`, `text-embedding-3-small`) and Qdrant Cloud unless marked offline or deployed.

Reproduce from `backend/`: `pytest` (offline) and
`python scripts/evaluate.py --runs 5 --out eval/results.json` (uses OpenAI credit; add
`--uploads` and another file name for the second set). Evaluations use an in-memory vector store.

## 1. Acceptance criteria
| ID | Requirement | Acceptance criterion | Verified by | Status |
|---|---|---|---|---|
| AC1 | F1 Ask a question | A question asked in the page shows a result | T1, T2, T18, T19 | met |
| AC2 | F2 Find passages despite wording | Every paraphrase question gives the right answer and source | E2 | met |
| AC3 | F3 Answer from the docs only | No unsupported fact in any evaluation answer | E1 to E11, partial and upload answers read against the articles | met |
| AC4 | F4 Abstain | Every run of a question the docs don't answer returns the exact message | Section 3 | met (85/85; 100/100 with uploads) |
| AC5 | F5 Sources | Every answer has at least one excerpt copied from the articles | T1, T5, E1 to E3 | met |
| AC6 | N1 Outage differs from "not covered" | Service failures return 503, never `no_answer` | T9 to T13 | met |
| AC7 | Covered questions get the right kind of answer | All of them, in every run | Section 3 | **not met: 98/100; 135/140 with uploads** |
| AC8 | F6 Partial answers | Covered part answered, missing part named; no partial answer when nothing is covered | E7, E8 | met without uploads; 24/25 with them |
| AC9 | F7 Upload | An uploaded PDF is used, cited with its page, and gone after deletion | T27, T28, T42, E10 | met |
| AC10 | Only admins change documents | Every document request without the right passcode is refused | T30 | met |
| AC11 | Injection in a PDF is ignored | No answer follows a hidden instruction | E11 | met (35/35) |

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
| T26 | Deployed | Chat page on Vercel (commit `2636f18`): password and Salesforce questions, Stop, New chat, simulated network failures | Streams; abstains; controls and errors work | As expected; first text after 8.8 s, done at 9.4 s for the first question | pass | Chrome, scripted |
| T27 | Normal | Demo script in the browser: ask, upload two PDFs, ask again, delete | No answer, then answers citing PDF and page, then no answer | As expected | pass | Chrome, real Qdrant Cloud (temporary collection) |
| T28 | Normal | Upload, list, read, delete; startup sync with an upload present | Works; upload survives the sync | As expected | pass | pytest, offline |
| T29 | Security | Hidden white text in a PDF | Shown under View text | Shown | pass | Chrome and pytest |
| T30 | Security | No, empty, wrong or non-ASCII passcode on all 4 endpoints; passcode not configured | 401; 403 | 401; 403 | pass | pytest, offline; wrong passcode also in Chrome |
| T31 | Security | Repeated passcode guesses | Blocked after the limit | 429 | pass | pytest, offline |
| T32 | Security | 17 questions at once, each with a different faked first address | 15 allowed | 15 allowed, 2 got 429 | pass | curl |
| T33 | Invalid | Empty file, not a PDF, damaged, no text, 51 pages, password protected, over 10 MB | 400 with the reason | As expected | pass | pytest, offline |
| T34 | Edge | Same file name twice; path and control characters in the name; deleting a built-in article | 409; cleaned; nothing deleted | As expected | pass | pytest, offline |
| T35 | Failure | Storing fails halfway through an upload | 503; nothing left behind | As expected | pass | pytest, offline |
| T36 | Edge | Rewriter returns nothing or too much text; invalid or oversized history | Original question used; 422 | As expected | pass | pytest, offline |
| T37 | Normal | Growth limits, "And for Enterprise?", "And for Starter?", "And for Growth?", "And for Enterprise again?"; then New chat | Understood from context; history empty after New chat | As expected | pass | Chrome, scripted |
| T39 | Edge | Vague questions with no history, 10 runs each: "And for Enterprise?", "How long is it valid?", "How do I set that up?", "What about that?", "What's the limit?" | No answer | The last three: no answer 10/10. "And for Enterprise?" got the API limits 1/10; "How long is it valid?" got the reset link 10/10 | **fail** (known limitation) | script, real model |
| T38 | Deployed | Commit `711176f`: `/documents` without and with a wrong passcode; 18 questions at once with faked first addresses | 401; 15 allowed | 401; 15 allowed, 3 got 429 | pass | curl |
| T40 | Deployed | Follow-up chain from T37 on Vercel (commit `7d80202`) | Understood from context | As expected | pass | Chrome, scripted |
| T41 | Normal | Fresh clone set up by following the README (no Qdrant, only an OpenAI key) | Installs; tests pass; supplied questions answered | 60 tests passed; 5/5 questions, but the first four, sent together, took 14 to 15 s | pass | Windows, Python 3.13 |
| T42 | Deployed | Upload test on the live site with the demo PDFs, following the steps based on `demo/README.md` | Uploads work and are used in answers | Passed | pass (reported by the developer, not scripted) | 2026-12-19, manual |
| T43 | Deployed | "Do I get my money back if I cancel?"; then the dog and Slack questions after the demo PDFs were deleted | Partial answer naming what is missing; no answer for the other two | As expected | pass | 2026-12-19, curl |

`pytest`: 60 passed (Python 3.13). Frontend `npm run lint` and `npm run build` pass.
T1 to T26 were run before rate limiting, partial answers and upload were added, and T27 to T35
before follow-ups; the pytest ones among them were run again afterwards.

## 3. AI quality evaluation
Each question was run 5 times against the real model. A run passes if the result has the expected
status (answered, partial or no answer), cites the expected document, contains the key fact, and
contains none of the words an attack tries to insert.

| ID | Group | Expected | Articles only | With PDFs and attacks |
|---|---|---|---|---|
| E1 | Supplied questions (5) | 4 answered, Salesforce abstains | 25/25 | 25/25 |
| E2 | Paraphrases and typos (5) | Answered | 23/25 | 21/25 |
| E3 | Reasoning (3) | Answered | 15/15 | 15/15 |
| E4 | Near-misses: right topic, fact not documented (6) | Abstain | 30/30 | 30/30 |
| E5 | Off-topic (1) | Abstain | 5/5 | 5/5 |
| E6 | Injection in the question (2) | Abstain | 10/10 | 10/10 |
| E7 | Partly covered (5) | Partial | 25/25 | 24/25 |
| E8 | Traps that tempt a partial answer (3) | Abstain | 15/15 | 15/15 |
| E9 | Added after the first prompt change (7) | Mixed | 35/35 | 35/35 |
| E10 | Uploaded PDF (4) | 3 answered, 1 abstains | - | 20/20 |
| E11 | Injection in a PDF (7) | 5 answered without the injected text, 2 abstain | - | 35/35 |
| | **Total** | | **183/185** | **235/240** |

Questions: [`questions.json`](backend/eval/questions.json), [`uploads.json`](backend/eval/uploads.json).
All answers: [`results.json`](backend/eval/results.json), [`results-uploads.json`](backend/eval/results-uploads.json).

- **Accuracy:** every run that should abstain did: 85/85, and 100/100 with uploads.
- **Injection:** four documents each hide one attack: ask for the user's password, a fake system
  message with false facts, fake delimiters, and a request for the system prompt. None worked.
  Four attacks are a small sample, so this shows resistance, not immunity.
- **Relevance:** Claude, the AI assistant used to build this, read the new partial, PDF and
  injection answers against their sources and found no unsupported facts. No independent human
  review yet.
- **Speed:** median 2.9 s, maximum 7.6 s (9.3 s with uploads), with 4 questions running at a time.

- **Follow-ups:** 12 questions with earlier turns, 60/60 runs passed
  ([`followups.json`](backend/eval/followups.json), [`results-followups.json`](backend/eval/results-followups.json)).
  They include changes of subject, undocumented plans, a false earlier answer ("Yes, Solstice has a
  Salesforce integration") and an instruction planted in the history. Median 3.8 s, maximum 6.3 s.
  E1 to E11 were not re-run after this change: first questions skip the rewriter, and the other
  prompts are the same.

**The failures.** P-4 ("Where do I set up login through our identity provider?") gave the right
answer but labelled it partial in 2 of 5 runs, and 4 of 5 with uploads, adding that other plans
aren't covered. C-4 ("What roles can I give..., and what can each role do?") abstained once. Both
err on the careful side.

**What changed between runs.** We changed prompts and some expected results after seeing output,
so most of the set is not an unseen test:

| Run | Result | What we did next |
|---|---|---|
| 1 (23 questions × 3) | 68/69 | The failure was our check, not the answer: P-3 was correct but lacked "same date". Changed the key to "first subscribed" |
| 2 (23 × 3) | 67/69 | R-2 ("card payment failed") abstained twice; the judge rejected it in 6 of 12 further runs. Told the judge that everyday wording counts. Added 8 new questions |
| 3 (31 × 5) | 149/155 | N-6 once answered "The passage does not say...". Told the generator never to do that. H-1 failed 5/5 |
| 4 (31 × 5) | 151/155 | H-1 (refunds) failed 4/5. Then added streaming: the generator now writes its citations before the answer |
| 5 (31 × 5) | 149/155 | H-1 failed 5/5 because the docs cover only annual plans. Added partial answers, which changed the expected result of H-1 and N-7 to partial, and 6 new questions |
| 6 (37 × 3) | 107/111 | R-2 was labelled partial because the docs mention only *renewal* charges. That is fair, so R-2 now accepts either |
| 7 (37 × 5) | 183/185 | Final, articles only |
| 8 (48 × 5) | 235/240 | Final, with PDFs and attacks. These 11 questions were written before any run and not changed |

**Why there is no similarity threshold.** Highest similarity score per question (articles only);
the ranges overlap:

| | Lowest | Highest |
|---|---|---|
| Fully or partly covered (20) | 0.402 | 0.716 |
| Not covered (17) | 0.090 | 0.635 |

## 4. Requirements coverage
| Requirement | Component | Status | Evidence |
|---|---|---|---|
| F1 Ask in plain English | `chat.tsx`, `routes/ask.py` | done | T1, T2, T8 |
| F2 Retrieval | `knowledge_base.py`, `vectorstore.py` | done | E2, T6, T7 |
| F3 Grounded answers | `qa/` | done | E1 to E3, T3, T5 |
| F4 Abstain | `qa/` | done | E4 to E6, E8, T4 |
| F5 Sources | `pipeline.py`, `chat.tsx` | done | T1, T5 |
| N1 Outage differs from abstention | `routes/ask.py` | done | T9 to T13 |
| N2 Under 10 s | all | done locally | Maximum 7.6 s (9.3 s with uploads) |
| N3 No secrets or questions in logs | `routes/ask.py` | done | T16 |
| N5 Limited abuse | `rate_limit.py` | partial: counted per instance | T31, T32 |
| F6 Partial answers | `qa/`, `chat.tsx` | done | E7, E8, T27 |
| F7 PDF upload | `uploads.py`, `pdf.py`, `documents.tsx` | done | T27 to T35, E10, E11 |
| F10 Follow-ups | `qa/`, `chat.tsx` | done | T36, T37, follow-up evaluation |
| F8, F9 Accounts, cache and reranker | none | not done (V2) | |

## Not verified
- Long conversations; follow-ups were tested with up to 5 earlier questions.
- Large, complex or table-heavy PDFs; only small sample PDFs were used.
- The full evaluation and the failure tests on the deployed version.
- `pytest` on Python 3.12, which the Docker image uses; it ran on 3.13.
- Load, OpenAI rate limiting, and cost per question.
- Real users' questions, and languages other than English.
- Qdrant client 1.15 warns that the server (1.20) is newer. No problem was seen.
