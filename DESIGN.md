# System Design Document

Detailed design. The short version is [`SOLUTION_DESIGN.md`](SOLUTION_DESIGN.md).

## 1. Problem Statement
Solstice Learning's support team keeps answering questions that the documentation already
answers. Admins need to ask in plain English and get an answer from the docs, and be told
plainly when the docs don't have one. A made-up answer is worse than no answer.

## 2. Target Users
- **Admins at customer companies**, especially new ones: ask the questions.
- **Solstice support team** (Elena Torres): benefits from fewer repeat questions.
- **Knowledge base admin** (V2): will maintain the articles. Today this is a developer.

## 3. Existing Workflow and Pain Points
1. An admin has a question, such as how long a reset link lasts.
2. They search through articles, or skip that and contact support.
3. Support finds the article and repeats what it says.

The admin waits, and support spends time on answers that already exist. How many tickets
this covers is unknown; we would ask Elena for ticket data (section 17).

## 4. Proposed Solution
A chat-style web page. The backend finds the most similar passages, a judge model
decides whether they are enough, and only then does a second model write a short answer. The
page streams the answer, then shows the source passages, or "I don't have an answer for that."

## 5. Assumptions
Kept in [`ASSUMPTIONS.md`](ASSUMPTIONS.md).

## 6. Functional Requirements
| ID | Requirement | Priority | Component |
|---|---|---|---|
| F1 | Ask a question in plain English | Must | `frontend/app/page.tsx`, `routes/ask.py` |
| F2 | Find relevant passages even when the wording differs | Must | `knowledge_base.py`, `vectorstore.py` |
| F3 | Answer only from the documentation | Must | `qa/llm.py`, `qa/pipeline.py` |
| F4 | Say "I don't have an answer for that" when the docs don't cover it | Must | judge in `qa/llm.py`, `qa/pipeline.py` |
| F5 | Show sources so answers can be checked | Should | `qa/pipeline.py`, `page.tsx` |
| F6 | Add and edit articles in the app | V2 | not built; edit `data/docs.json` |
| F7 | User accounts and roles | V2 | not built |
| F8 | Semantic cache, cross-encoder reranker | V2 | not built |

## 7. Non-Functional Requirements
| ID | Requirement | How |
|---|---|---|
| N1 | An outage is never shown as "not in the docs" | Failures return 503, abstentions return 200 with `no_answer` |
| N2 | Typical answer in under 10 s, with visible progress | Measured median 2.7 s, maximum 6.8 s (local backend, 155 runs); stages and text are streamed |
| N3 | No secrets or question text in logs or errors | Only exception types and document IDs are logged |
| N4 | Small enough for one person to explain and run | One endpoint, no relational database, no agent |

## 8. MVP Scope
F1 to F5 over the six supplied articles. The template's chat agent, Neon database, chat
history and public document upload were removed: the agent could answer from general
knowledge, and open upload let anyone change the knowledge base.

## 9. System Architecture
```mermaid
flowchart LR
    U[Admin's browser] --> FE["Next.js page<br/>(Vercel)"]
    FE -- "POST /ask/stream" --> API["FastAPI<br/>(Cloud Run)"]
    API --> P["qa/pipeline.py"]
    P -- "1. similar chunks" --> QD[(Qdrant Cloud)]
    P -- "2. judge, 3. generate" --> OAI[(OpenAI)]
    DOCS["data/docs.json"] -- "synced at startup" --> KB["knowledge_base.py"]
    KB --> QD
    KB -- "embeddings" --> OAI
```

| Module | Job |
|---|---|
| `routes/ask.py` | HTTP: validate the question, report failures. `/ask/stream` for the page, `/ask` for a single JSON response |
| `qa/pipeline.py` | The workflow and every decision to abstain |
| `qa/llm.py` | Prompts, output schemas and the two model calls |
| `knowledge_base.py` | Load, chunk and sync the articles |
| `vectorstore.py` | Qdrant and embedding clients |

[`ARCHITECTURE.png`](ARCHITECTURE.png) is the V2 vision, not what is built.

## 10. End-to-End Data Flow
**Startup:** load `docs.json` → split into 11 chunks of up to 400 characters at sentence
boundaries → compare IDs with Qdrant → embed only new chunks, delete stale ones. A chunk's ID
is derived from its text, so unchanged articles are not embedded again.

**Each question:**
```mermaid
flowchart TD
    Q[Question] --> V{3 to 500 characters?}
    V -- no --> E422[422]
    V -- yes --> R["Retrieve the 5 most similar chunks,<br/>labelled P1 to P5"]
    R --> J{"Judge: sufficient,<br/>and which passages?"}
    J -- "no, or no valid label" --> N["I don't have an answer for that"]
    J -- yes --> G["Generator sees only the approved<br/>passages and writes its citations first"]
    G --> C{"Cites an approved passage,<br/>and answer not empty?"}
    C -- no --> N
    C -- yes --> S["Stream the answer text"] --> A["Final answer + excerpts<br/>copied from our data"]
    R & J & G -. "service fails" .-> E503["temporarily unavailable<br/>(503, or an error event when streaming)"]
```

**Streaming.** `/ask/stream` sends one JSON event per line: `stage` (searching, checking,
writing), `delta` (text), then `done` with the full result, or `error`. If the stream ends
without `done`, the page replaces the partial text with an error, because half an answer
without sources could mislead. `/ask` runs the same pipeline and returns only the result.

## 11. Role of AI
| Step | AI? | Why |
|---|---|---|
| Retrieval | Embeddings | "My colleague needs access" must find "Inviting Team Members" |
| Sufficiency | LLM judge | "Is this passage about exports?" and "does it say PDF works?" are different questions; similarity answers only the first |
| Answer text | LLM | Short, direct answers that can combine articles (API + SSO → Enterprise) |
| Validation, citation check, abstention message | No, plain code | Must be predictable |

Returning raw passages without an LLM was a valid option, but similarity alone can't decide
when to abstain (section 13).

## 12. Technology Choices and Justifications
| Area | Choice | Why |
|---|---|---|
| Backend | FastAPI (Python) | Built-in validation; good LLM libraries |
| Workflow | Plain functions in a fixed order | Every question takes the same path, so an agent would add risk for no gain |
| Model access | LangChain `init_chat_model`, structured output | Pydantic-validated output; model set by `LLM_MODEL` |
| LLM | OpenAI `gpt-6-luna`, for both calls | Passed the evaluation. Replaced `gpt-5-mini`, which OpenAI has retired (404) |
| Embeddings | OpenAI `text-embedding-3-small` | Same key as the LLM; retrieval was good enough in the evaluation |
| Vector DB | Qdrant Cloud | Managed; runs in memory for tests |
| Hosting | Cloud Run (backend), Vercel (frontend) | HTTPS and deploy on push, no servers to run |

## 13. Alternatives Considered
- **Similarity threshold instead of a judge:** faster and free, but it doesn't work here. The
  unanswerable "Can I export reports to PDF?" scores 0.635; the answerable "Our card payment
  failed" scores 0.419. Any cut-off gets one of them wrong.
- **One LLM call that judges and answers:** one call fewer. Rejected because the model writing
  the answer would also decide whether it may, and the gate couldn't be tested alone.
- **All six articles in one prompt, no retrieval:** simplest, and it would fit today. Rejected
  because the client expects to add articles.
- **Keyword search (starter kit):** no API cost, but weak on paraphrases. Its `chunk_text` also
  drops the end of every article: D-02 and D-05 yield no chunks, and the 15-minute expiry,
  10,000-row cap and rate limits are lost.
- **Streaming the answer as it is written, then checking citations:** the usual approach, but it
  could show text that then has to be withdrawn.
- **Typing animation over a finished answer:** simpler, but it only adds delay.
- **Tool-using agent (template):** could skip the search or answer from general knowledge.
- **Neon Postgres:** nothing to store without accounts, chat history or uploads.

## 14. Trade-offs
- **Strict over helpful:** some answerable questions get no answer (section 19).
- **Two calls:** more latency and cost per answered question. Abstentions usually cost one call.
- **Streaming:** most of the wait is before the first word (about 3 to 4 s; the text then takes
  under 1 s), so the progress messages help more than the streamed text. It costs a second
  endpoint and a small event format.
- **No conversation memory:** simpler and each answer is checkable, but no follow-ups.
- **Articles in the repo:** versioned and reviewable, but an edit needs a deploy.
- **Sync endpoints:** simple; each waiting question holds a thread.
- **No LLM fallback:** during an OpenAI outage the app says so rather than showing raw
  passages that were never judged.

## 15. Security and Privacy
| Risk | In place | Production would add |
|---|---|---|
| Leaked keys | Env vars only; `.env` is gitignored | Secret Manager, key rotation |
| Prompt injection | Instructions only in the system prompt; input marked as data; models have no tools; generator sees only approved passages | Larger adversarial test set |
| Hallucination | Judge gate; answer must cite an approved passage; excerpts copied from our data | Automated groundedness check on samples |
| Untrusted model output | Pydantic schema; invented labels dropped; shown as plain text, never as HTML | Same |
| Bad or huge input | 3 to 500 characters, otherwise 422 | Same |
| Knowledge base tampering | No write endpoint | Admin role with audit log |
| Data exposure | The app doesn't store or log questions; errors are generic | Retention agreement with OpenAI; PII detection before any cache |
| **Cost abuse: `/ask` is public and spends OpenAI credit** | Length limit; optional `APP_API_KEY` | Login, per-user rate limits, spending cap in OpenAI |

A citation check proves that a passage was cited, not that every word follows from it. That
remaining risk is why the excerpt is shown.

`APP_API_KEY` is weak protection for the web app: the browser has to hold the key, so any
visitor can read it. CORS limits browsers only, not scripts.

Questions are sent to OpenAI, so users shouldn't type personal data.

## 16. Failure Scenarios and Mitigation
| Failure | Behaviour |
|---|---|
| OpenAI down, rate limited, bad key or retired model | 503 "temporarily unavailable"; temporary errors are retried once; error type logged |
| OpenAI slow | 20 s timeout per attempt, one retry |
| Qdrant down | 503 |
| Either down at startup | App still starts; `/health` shows `not_ready`; the next question retries the sync |
| Malformed or cut-off model output | 503 |
| Any failure after streaming has started | `error` event; the page replaces partial text with the message |
| User presses Stop | The page stops; partial text is marked incomplete |
| Inconsistent output (no or invented citations) | Abstains |
| Embedding model changed but not the collection | Sync refuses, logged as `RuntimeError`; questions return 503 |
| Backend unreachable | Page says it couldn't reach the assistant |

## 17. Success Metrics and Evaluation
Measured now (`backend/scripts/evaluate.py`, results in [`VERIFICATION.md`](VERIFICATION.md)):
- Unsupported questions answered: target 0. The most important number.
- Answerable questions answered correctly with the right source.

To measure after launch: repeat tickets on documented topics, share of questions with no
answer (which also shows gaps in the docs), and user feedback on answers.

## 18. Deployment Architecture
- **Frontend:** Vercel, root directory `frontend/`, env var `NEXT_PUBLIC_API_URL`.
- **Backend:** Cloud Run (us-east4), built from `backend/Dockerfile` on push to `main`. The
  articles are in the image. Env vars are set in the Cloud Run console.
- **Vectors:** Qdrant Cloud (AWS us-east-2), collection `solstice-docs`. The app owns this
  collection and deletes anything in it that isn't in `docs.json`.
- **Scaling:** the backend keeps no user state, so instances can be added freely. We expect
  OpenAI rate limits to be the first bottleneck (not tested).

## 19. Current Limitations
- "Do I get my money back if I cancel?" usually gets no answer, because the docs cover only
  annual plans. "Our card payment failed" is occasionally refused too.
- The page looks like a chat but doesn't remember earlier questions.
- Questions with several parts get no answer if any part isn't covered.
- The evaluation set is small and written by us; fact checks are keyword based.
- No follow-up questions, no accounts, no rate limiting, English only.
- Cost per question hasn't been measured.
- Cold start of about 10 s on Cloud Run when idle.

## 20. Future Improvements
In order of value:
1. Rate limiting and login, before any real launch.
2. Record unanswered questions (with consent), so Elena can see what the docs are missing.
3. Admin document management with roles.
4. Answer the covered part of a question and name the part that isn't.
5. Reranker and semantic cache, once size or traffic justifies them.
