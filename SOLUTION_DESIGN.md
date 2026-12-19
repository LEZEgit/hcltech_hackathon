# Solution Design — Docs Q&A Assistant

## 1. Problem Statement

Solstice Learning's support team repeatedly receives questions whose answers already exist in company documentation. Users need a convenient way to ask plain-English questions without manually searching through articles. The system must prioritize grounded answers over guessing and explicitly acknowledge when the documentation does not provide sufficient information.

## 2. Requirements and MVP Scope

- Provide a natural-language question-answering interface.
- Retrieve relevant information from the company documentation and generate answers grounded in that information.
- Return “I don't have an answer for that” when the available evidence is insufficient.
- Include source citations so users can verify answers and build trust in the system.

The MVP focuses on the core question-answering workflow using the six supplied documentation articles. PDF upload by an admin was added once the core was working. User accounts and caching are outside the scope.

## 3. Assumptions and Target Users

- Company documentation is the authoritative knowledge source for the assistant.
- The initial knowledge base consists of the supplied articles.
- Following the client discussion about adding more documentation, the proposed application distinguishes two roles: **Knowledge Base Admin**, who can manage documents and ask questions, and **Regular User**, who can ask questions only. A shared passcode, checked by the backend, protects document management; individual accounts are deferred to V2.

## 4. Overall Design

```mermaid
flowchart LR
    U[Admin] -->|question| FE[Next.js page] --> API[FastAPI]
    API -->|embed + search| QD[(Qdrant)]
    AD[Knowledge base admin] -->|PDF + passcode| API
    QD -->|top 5 chunks| J{Judge LLM: how much<br/>is covered?}
    J -->|none| N["I don't have an answer for that"]
    J -->|all or part, approved chunks only| G[Generation LLM] --> A["Answer + sources<br/>(+ what is not covered)"]
```

This is the MVP as built. [`ARCHITECTURE.png`](ARCHITECTURE.png) shows the longer-term (V2) vision, including the semantic cache and reranker that are out of scope here (section 8).

The system follows a Retrieval-Augmented Generation (RAG) approach:

1. Chunk the documentation, generate embeddings and store them in Qdrant with source information.
2. Accept a natural-language question through the frontend (a follow-up is first rewritten as a full question) and embed it for semantic retrieval.
3. Retrieve relevant candidate chunks from Qdrant.
4. Use a Judge LLM to assess and filter the retrieved evidence for relevance and determine whether it collectively supports an answer.
5. If the evidence answers none of the question, return the abstention message without invoking the Generation LLM.
6. Otherwise, pass the approved evidence to the Generation LLM to produce a grounded answer with source citations. If only part of the question is covered, the page names the missing part.

The Judge LLM serves as the MVP's relevance and evidence-sufficiency gate. A dedicated cross-encoder reranker is deferred to a future version.

## 5. Technology Stack

| Component | Technology |
| --- | --- |
| Frontend | Next.js |
| Backend | Python / FastAPI |
| Vector database | Qdrant |
| Embeddings | OpenAI `text-embedding-3-small` |
| Evidence assessment and filtering | OpenAI Judge LLM |
| Answer generation | OpenAI Generation LLM |

## 6. Design Decisions and Trade-offs

- **LLM versus extractive search:** An LLM can synthesize information, combine evidence across documents and produce readable answers. This improves usability compared with returning raw excerpts, at the cost of additional latency, API expenditure and hallucination risk.
- **Semantic retrieval:** Embeddings help retrieve passages even when the user's wording differs from the documentation.
- **Judge LLM:** Relevance alone does not establish that a passage answers the question. A separate evidence assessment provides an explicit abstention gate, although the judge itself can make mistakes and adds latency and cost.
- **Citations:** Source attribution improves transparency and enables users to verify the generated answer.
- **No similarity threshold:** In our evaluation an unanswerable question ("Can I export reports to PDF?") scored 0.635 while an answerable one ("Our card payment failed…") scored 0.419. No cut-off separates them, which is why a judge decides.
- **RAG for six articles:** All six would fit in one prompt today. Retrieval is chosen because the client expects to add documentation; the cost is a vector database to run.
- **Streaming without weakening the gate:** Answers appear word by word, but the model must name its sources first, and the backend checks them before sending any text.
- **Uploaded PDFs are untrusted:** A PDF can hide instructions to the model. Upload needs the passcode, the admin sees the extracted text including invisible text, and the models have no tools. In 35 test runs with four injection attacks loaded, none was followed. False *facts* are not caught, so trust in whoever uploads still matters.
- **Follow-ups without trusting the chat:** Earlier turns are used only to rewrite the question. They never count as evidence, so a wrong earlier answer can't support a new one.
- **MVP-first scope:** Prioritize reliable retrieval, evidence assessment and grounded generation before adding operational and optimization features.

## 7. Evaluation

The five supplied example questions provide the initial evaluation inputs. The expected behavior is a correct, documentation-grounded answer with citations when evidence exists, and an explicit abstention when it does not.

We extended these to 37 questions, adding paraphrases, near-misses (same topic, fact not documented), partly covered questions and prompt injection, and ran each 5 times against the real model:

- Supplied questions: 25 of 25 runs correct.
- Questions the docs don't answer: 85 of 85 runs abstained.
- Questions the docs answer fully or partly: 98 of 100 runs correct. The 2 failures labelled a complete answer as partial.
- With sample PDFs and injection attacks added (48 questions): 235 of 240 runs correct, and 100 of 100 abstained where they should.
- Follow-up questions, including ones with a false earlier answer (12 questions): 60 of 60 runs correct.

This is a small set that we wrote ourselves, so it is evidence, not a guarantee. Details, including prompt changes made along the way, are in [`VERIFICATION.md`](VERIFICATION.md); the detailed design is in [`DESIGN.md`](DESIGN.md).

## 8. Future Scope

- **Cross-encoder reranking:** Introduce a dedicated relevance-scoring stage before the Judge LLM.
- **Semantic caching:** Reuse answers to frequently asked, semantically equivalent questions to reduce repeated LLM calls. Cache admission, replacement and invalidation policies remain to be decided.
- **Accounts and RBAC:** Replace the shared passcode with individual logins and a record of who changed what.
- **PII detection:** Prevent sensitive questions from entering the semantic cache.
- **Human-in-the-loop (HITL):** Introduce human review to improve system reliability.
