# Solution Design — Docs Q&A Assistant

## 1. Problem Statement

Solstice Learning's support team repeatedly receives questions whose answers already exist in company documentation. Users need a convenient way to ask plain-English questions without manually searching through articles. The system must prioritize grounded answers over guessing and say so when the documentation does not cover something.

## 2. Requirements and MVP Scope

- Provide a natural-language question-answering interface.
- Retrieve relevant documentation and generate answers grounded in it.
- Return “I don't have an answer for that” when the available evidence is insufficient.
- Cite sources so users can verify answers.

The MVP covers this workflow for the six supplied articles. PDF upload by an admin, partial answers and follow-up questions were added once the core was working. Accounts and caching are out of scope.

## 3. Assumptions and Target Users

- **A wrong answer is worse than no answer**, so when in doubt the assistant abstains.
- Company documentation is the only authoritative source, and is correct.
- A documented limit can answer "no"; missing information cannot (Salesforce is "not covered").
- The client will add more documents, as text-based PDFs.
- There are two roles: **Regular User**, who asks questions, and **Knowledge Base Admin**, who also manages documents. A shared passcode protects document management.

All assumptions, with their impact if wrong, are in [`ASSUMPTIONS.md`](ASSUMPTIONS.md).

## 4. Overall Design

```mermaid
flowchart LR
    U[User] -->|question| FE[Next.js page] --> API[FastAPI]
    AD[Knowledge Base Admin] -->|PDF + passcode| FE
    API -->|embed + search or store| QD[(Qdrant)]
    QD -->|top 5 chunks| J{Judge LLM: how much<br/>is covered?}
    J -->|none| N["I don't have an answer for that"]
    J -->|all or part, approved chunks only| G[Generation LLM] --> A["Answer + sources<br/>(+ what is not covered)"]
```

The system follows a Retrieval-Augmented Generation (RAG) approach:

1. Chunk the documentation, embed it and store it in Qdrant with its source.
2. Accept a question (a follow-up is first rewritten as a full question) and retrieve the most similar chunks.
3. A Judge LLM decides whether the chunks answer all, part or none of the question, and which ones count.
4. If none, return the abstention message without calling the Generation LLM.
5. Otherwise, the Generation LLM answers from the approved chunks only, with citations. If only part is covered, the page names the missing part.

**Stack:** Next.js (Vercel), Python / FastAPI (Cloud Run), Qdrant, OpenAI `text-embedding-3-small` for embeddings and `gpt-6-luna` as judge and generator. [`docs/ARCHITECTURE_V2.png`](docs/ARCHITECTURE_V2.png) shows the longer-term (V2) vision, not what is built.

## 5. Design Decisions and Trade-offs

- **LLM versus extractive search:** An LLM gives short, readable answers and can combine documents, at the cost of latency, API spend and hallucination risk.
- **A judge instead of a similarity threshold:** Relevance does not mean a passage answers the question. An unanswerable question ("Can I export reports to PDF?") scored 0.635 while an answerable one ("Our card payment failed…") scored 0.419, so no cut-off separates them. The judge adds a call and can itself be wrong.
- **RAG for six articles:** All six would fit in one prompt today. Retrieval is for the documents the client expects to add.
- **Streaming without weakening the gate:** The model must name its sources first, and the backend checks them before sending any text.
- **Follow-ups without trusting the chat:** Earlier turns only help rewrite the question. They never count as evidence.
- **Uploaded PDFs are untrusted:** A PDF can hide instructions to the model. Upload needs the passcode, the admin can view all extracted text, and the models have no tools. False *facts* in a PDF are not caught.

## 6. Evaluation

Each question was run 5 times against the real model:

| Set | Correct runs |
| --- | --- |
| The 5 supplied questions | 25 of 25 |
| 37 article questions, including the supplied ones | 183 of 185 |
| — of which not covered by the docs (must abstain) | 85 of 85 |
| Those 37 plus questions on sample PDFs and 4 injection attacks (48) | 235 of 240 |
| Follow-ups, some with a false earlier answer (12) | 60 of 60 |

We wrote most of this small set ourselves and adjusted prompts and some expected results along the way, so it is evidence, not a guarantee. Details are in [`VERIFICATION.md`](VERIFICATION.md), and the full design is in [`docs/DETAILED_DESIGN.md`](docs/DETAILED_DESIGN.md).

## 7. Future Scope

- **More time:** individual accounts with roles and a record of changes; human review of uploads and sampled answers.
- **More data:** real support questions, to evaluate on what admins actually ask and to show what the docs are missing.
- **More budget or traffic:** a cross-encoder reranker before the judge as the documentation grows, and a semantic cache for repeated questions that never stores personal data.
