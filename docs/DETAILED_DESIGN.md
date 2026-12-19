# Detailed Design (reference)

**Start with [`SOLUTION_DESIGN.md`](../SOLUTION_DESIGN.md)**, the design document for this submission. This file is
optional: it adds the full requirements, data flow, security and failure handling behind it.

## 1. Problem Statement
Solstice Learning's support team keeps answering questions that the documentation already
answers. Admins need to ask in plain English and get an answer from the docs, and be told
plainly when the docs don't have one. A made-up answer is worse than no answer.

## 2. Target Users
- **Admins at customer companies**, especially new ones: ask the questions.
- **Solstice support team** (Elena Torres): benefits from fewer repeat questions.
- **Knowledge base admin**: adds and removes documents.

## 3. Existing Workflow and Pain Points
1. An admin has a question, such as how long a reset link lasts.
2. They search through articles, or skip that and contact support.
3. Support finds the article and repeats what it says.

The admin waits, and support spends time on answers that already exist. How many tickets
this covers is unknown; we would ask Elena for ticket data (section 17).

## 4. Proposed Solution
A chat-style web page. The backend finds the most similar passages, a judge model
decides how much of the question they answer, and only then does a second model write a short
answer. An admin can add PDFs to the knowledge base. The
page streams the answer, then shows the source passages, or "I don't have an answer for that."

## 5. Assumptions
Kept in [`ASSUMPTIONS.md`](../ASSUMPTIONS.md).

## 6. Functional Requirements
| ID | Requirement | Priority | Component |
|---|---|---|---|
| F1 | Ask a question in plain English | Must | `frontend/app/chat.tsx`, `routes/ask.py` |
| F2 | Find relevant passages even when the wording differs | Must | `knowledge_base.py`, `vectorstore.py` |
| F3 | Answer only from the documentation | Must | `qa/llm.py`, `qa/pipeline.py` |
| F4 | Say "I don't have an answer for that" when the docs don't cover it | Must | judge in `qa/llm.py`, `qa/pipeline.py` |
| F5 | Show sources so answers can be checked | Should | `qa/pipeline.py`, `chat.tsx` |
| F6 | Answer the covered part of a question and name the rest | Should | `qa/llm.py`, `qa/pipeline.py`, `chat.tsx` |
| F7 | Admin uploads, inspects and deletes PDFs | Should | `routes/documents.py`, `uploads.py`, `pdf.py`, `documents.tsx` |
| F10 | Understand follow-up questions | Should | `qa/llm.py` (rewriter), `qa/pipeline.py`, `chat.tsx` |
| F8 | Individual accounts and roles | V2 | not built; one shared passcode |
| F9 | Semantic cache, cross-encoder reranker | V2 | not built |

## 7. Non-Functional Requirements
| ID | Requirement | How |
|---|---|---|
| N1 | An outage is never shown as "not in the docs" | Failures return 503, abstentions return 200 with `no_answer` |
| N2 | Typical answer in under 10 s, with visible progress | Measured median 2.9 s, maximum 7.6 s (local backend, 185 runs); stages and text are streamed |
| N3 | No secrets or question text in logs or errors | Only exception types and document IDs are logged |
| N4 | Small enough for one person to explain and run | One workflow, no relational database, no agent |
| N5 | Limited cost if the public endpoint is abused | Limits per client and in total (`rate_limit.py`) |

## 8. MVP Scope
F1 to F5 over the six supplied articles came first. F6, F7 and F10 were added after those were
deployed and tested. The template's chat agent, Neon database, chat
history and public document upload were removed: the agent could answer from general
knowledge, and open upload let anyone change the knowledge base. Upload is back, but behind a passcode.

## 9. System Architecture
```mermaid
flowchart LR
    U[Admin's browser] --> FE["Next.js page<br/>(Vercel)"]
    FE -- "POST /ask/stream" --> API["FastAPI<br/>(Cloud Run)"]
    API --> RL["rate limit"] --> P["qa/pipeline.py"]
    P -- "1. similar chunks" --> QD[(Qdrant Cloud)]
    P -- "0. rewrite follow-up,<br/>2. judge, 3. generate" --> OAI[(OpenAI)]
    DOCS["data/docs.json"] -- "synced at startup" --> KB["knowledge_base.py"]
    KB --> QD
    KB -- "embeddings" --> OAI
    FE -- "PDF + passcode" --> API
    RL -- "passcode check" --> UP["pdf.py + uploads.py"]
    UP --> QD
    UP -- "embeddings" --> OAI
```

| Module | Job |
|---|---|
| `routes/ask.py` | HTTP: validate the question, report failures. `/ask/stream` for the page, `/ask` for a single JSON response |
| `qa/pipeline.py` | The workflow and every decision to abstain |
| `qa/llm.py` | Prompts, output schemas and the model calls |
| `knowledge_base.py` | Load, chunk and sync the built-in articles |
| `routes/documents.py` | HTTP for document management |
| `uploads.py`, `pdf.py` | Store and remove uploads; turn a PDF into text within limits |
| `auth.py`, `rate_limit.py` | Passcode check; calls per minute |
| `vectorstore.py` | Qdrant and embedding clients |

[`ARCHITECTURE_V2.png`](ARCHITECTURE_V2.png) is the V2 vision, not what is built.

## 10. End-to-End Data Flow
**Startup:** load `docs.json` → split into 11 chunks of up to 400 characters at sentence
boundaries → compare IDs with Qdrant → embed only new chunks, delete stale ones. A chunk's ID
is derived from its text, so unchanged articles are not embedded again. Uploads are marked
`source: upload`, and this step leaves them alone.

**Upload:** rate limit → passcode → size, type, page and text limits → text of each page → chunks
with page numbers → Qdrant. If storing fails halfway, the chunks already stored are removed.

**Each question:**
```mermaid
flowchart TD
    Q[Question] --> V{3 to 500 characters?}
    V -- no --> E422[422]
    V -- "yes, with history" --> W["Rewriter: make the follow-up<br/>a full question"] --> R
    V -- "yes, first question" --> R["Retrieve the 5 most similar chunks,<br/>labelled P1 to P5"]
    R --> J{"Judge: all, part or none<br/>covered, by which passages?"}
    J -- "none, or no valid label" --> N["I don't have an answer for that"]
    J -- "all or part" --> G["Generator sees only the approved<br/>passages and writes its citations first"]
    G --> C{"Cites an approved passage,<br/>and answer not empty?"}
    C -- no --> N
    C -- yes --> S["Stream the answer text"] --> A["Final answer + excerpts from our data<br/>+ what is not covered, if partial"]
    R & J & G -. "service fails" .-> E503["temporarily unavailable<br/>(503, or an error event when streaming)"]
```

**Follow-ups.** The browser sends the last 3 exchanges with each question, and the server stores
none. One model call turns "And for Enterprise?" into "What are the API rate limits for the
Enterprise plan?", and the page shows this as "Understood as". The history goes no further: the
judge and generator see only the full question, so an earlier answer, real or faked, is never
evidence.

**Streaming.** `/ask/stream` sends one JSON event per line: `stage` (understanding, searching,
checking, writing), `delta` (text), then `done` with the full result, or `error`. If the stream ends
without `done`, the page replaces the partial text with an error, because half an answer
without sources could mislead. `/ask` runs the same pipeline and returns only the result.

## 11. Role of AI
| Step | AI? | Why |
|---|---|---|
| Retrieval | Embeddings | "My colleague needs access" must find "Inviting Team Members" |
| Follow-ups | LLM rewriter | Working out what "it" or "that plan" refers to needs language understanding |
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
| LLM | OpenAI `gpt-6-luna`, for all calls | Passed the evaluation. Replaced `gpt-5-mini`, which OpenAI has retired (404) |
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
- **Giving the whole conversation to the judge and generator:** saves the rewriting call, but an
  earlier answer could then be treated as a source.
- **Storing conversations on the server:** needed only for history across devices or visits. It
  would add a database and personal data to protect.
- **Tool-using agent (template):** could skip the search or answer from general knowledge.
- **Neon Postgres:** not needed. Uploads fit in Qdrant next to their vectors, and there are no
  accounts or chat history.
- **Role dropdown without a passcode:** simplest demo, rejected because the site is public and
  anyone could have changed the answers.
- **Blocking PDFs that look like injection:** keyword filters miss rephrased attacks and block
  innocent text. Showing the admin the extracted text is simpler and more honest.

## 14. Trade-offs
- **Strict over helpful:** some answerable questions get no answer (section 19).
- **Partial answers:** more useful, but the note on what is missing is written by the judge and
  has no citation, and a user may overlook it.
- **Uploads live only in Qdrant:** no extra database, but the original PDF isn't kept, so a new
  embedding model means uploading again.
- **In-memory rate limit:** no extra service, but each instance counts separately and a restart
  resets it.
- **Two calls:** more latency and cost per answered question. Abstentions usually cost one call.
- **Streaming:** most of the wait is before the first word (about 3 to 4 s; the text then takes
  under 1 s), so the progress messages help more than the streamed text. It costs a second
  endpoint and a small event format.
- **Follow-ups cost one more model call:** about 1 s more at the median. First questions are not
  affected. A wrong rewrite would answer the wrong question, which is why it is shown.
- **Articles in the repo:** versioned and reviewable, but an edit needs a deploy.
- **Sync endpoints:** simple; each waiting question holds a thread.
- **No LLM fallback:** during an OpenAI outage the app says so rather than showing raw
  passages that were never judged.

## 15. Security and Privacy
| Risk | In place | Production would add |
|---|---|---|
| Leaked keys | Env vars only; `.env` is gitignored | Secret Manager, key rotation |
| Prompt injection | Instructions only in the system prompt; question and passages sent as JSON, so text can't fake the end of a passage; models told to ignore instructions in them; no tools; admin can view all extracted text, including invisible text | Larger adversarial test set; scan uploads and alert |
| **False facts in an upload** | Only passcode holders can upload; answers name the document and page | Review before publishing; record of who uploaded what |
| Harmful or huge PDF | 10 MB, 50 pages, 200,000 characters; encrypted and damaged files rejected; file name cleaned; text only, nothing in the PDF is run | Parse in a separate process with time and memory limits |
| Hallucination | Judge gate; answer must cite an approved passage; excerpts copied from our data | Automated groundedness check on samples |
| Faked conversation history | Length limits; used only to rewrite the sender's own question, never as evidence | Same |
| Untrusted model output | Pydantic schema; invented labels dropped; shown as plain text, never as HTML | Same |
| Bad or huge input | 3 to 500 characters, otherwise 422 | Same |
| Knowledge base tampering | `ADMIN_PASSCODE` checked by the backend on every document request; upload is off if it isn't set; guesses are rate limited; built-in articles can't be deleted | Individual accounts, audit log |
| Data exposure | The app doesn't store or log questions; errors are generic | Retention agreement with OpenAI; PII detection before any cache |
| **Cost abuse: `/ask` is public and spends OpenAI credit** | Length limit; 15 questions a minute per client and 60 in total, per instance; optional `APP_API_KEY` | Login, shared rate-limit store, spending cap in OpenAI |

A citation check proves that a passage was cited, not that every word follows from it. That
remaining risk is why the excerpt is shown.

**The role dropdown is not a security control.** It only changes what the page shows; the passcode
check in the backend is the control. The passcode is kept in the page's memory, so a reload asks
again.

**Known gap:** the Sources section shows the raw passage, so a hidden instruction in a PDF is
visible to a user who opens that source, even though the answer ignores it. The admin's
**View text** check is what should catch it before then.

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
| Too many requests | 429 with the seconds to wait |
| Unusable PDF (scan, encrypted, damaged, too large) | 400 with the reason |
| Upload fails halfway | 503; stored chunks are removed |
| Backend unreachable | Page says it couldn't reach the assistant |

## 17. Success Metrics and Evaluation
Measured now (`backend/scripts/evaluate.py`, results in [`VERIFICATION.md`](../VERIFICATION.md)):
- Unsupported questions answered: target 0. The most important number.
- Answerable questions answered correctly with the right source.

To measure after launch: repeat tickets on documented topics, share of questions with no
answer (which also shows gaps in the docs), and user feedback on answers.

## 18. Deployment Architecture
- **Frontend:** Vercel, root directory `frontend/`, env var `NEXT_PUBLIC_API_URL`.
- **Backend:** Cloud Run (us-east4), built from `backend/Dockerfile` on push to `main`. The
  articles are in the image. Env vars are set in the Cloud Run console.
- **Vectors:** Qdrant Cloud (AWS us-east-2), collection `solstice-docs`. The app owns this
  collection and deletes anything in it that is neither in `docs.json` nor uploaded.
- **Scaling:** the backend keeps no user state, so instances can be added freely. We expect
  OpenAI rate limits to be the first bottleneck (not tested).

## 19. Current Limitations
- It sometimes labels a complete answer as partial, for example by noting that SSO isn't
  described for other plans.
- Without earlier questions, a vague one such as "How long is it valid?" may be answered by guessing
  the subject instead of abstaining. The answer names the subject it assumed.
- Follow-ups use only the last 3 exchanges, and a page reload clears the conversation.
- One shared admin passcode: no record of who changed what.
- False statements in an uploaded PDF are repeated as answers.
- No scanned PDFs; tables may come out garbled; a document is replaced by deleting it first.
- The evaluation set is small and written by us; fact checks are keyword based.
- Rate limits are per instance. English only. Cost per question hasn't been measured.
- Cold start of about 10 s on Cloud Run when idle.

## 20. Future Improvements
In order of value:
1. Individual accounts with roles and an audit log, before any real launch.
2. Record unanswered questions (with consent), so Elena can see what the docs are missing.
3. Keep the original PDFs, and support Word files and scans.
4. Reranker and semantic cache, once size or traffic justifies them.
