# Assumptions

The problem statement is ambiguous. Every interpretation we build on is recorded here,
so it can be checked, explained to judges, and changed if it turns out wrong.

Status: **open** (our guess), **confirmed** (checked with the organisers or the problem
statement), **dropped** (no longer holds; say what replaced it).

| ID | Assumption | Basis | Impact if wrong | Status |
|---|---|---|---|---|
| A1 | The supplied articles are the only source of truth and are correct | Elena: "a real answer pulled from our documentation" | Wrong articles give wrong answers; citations let users notice | open |
| A2 | A wrong answer costs more than a missing one, so doubt means abstaining | Elena: "I'd much rather it say 'I don't have an answer for that'" | Too many abstentions; the judge prompt would be loosened | confirmed |
| A3 | If the docs support only part of a question, the whole question gets no answer | Follows from A2; a partial answer can look complete | Users must ask one thing at a time (the page suggests this) | open |
| A4 | A documented limit can answer "no" (50,000 rows: no, the cap is 10,000), but silence can't (Salesforce: not covered, rather than "no") | Elena's ask; note on Q-5 in the example questions | Answers to "can I...?" questions would change | open |
| A5 | Each question stands alone; no conversation memory | Elena describes typing "a plain-English question" | Follow-ups such as "and for Enterprise?" don't work. The chat layout may lead users to expect them, so the page says each question stands alone | open |
| A6 | The articles contain no confidential data and may be sent to OpenAI | They are customer-facing product docs | Would need a self-hosted model or a data agreement | open |
| A7 | Articles change rarely, so updating a file and redeploying is enough for now | Six static articles supplied | Admin document management moves up from V2 | open |
| A8 | Questions and docs are in English | All supplied data is English | Other languages are untested | open |
