# Assumptions

The problem statement is ambiguous. Every interpretation we build on is recorded here,
so it can be checked, explained to judges, and changed if it turns out wrong.

Status: **open** (our guess), **confirmed** (checked with the organisers or the problem
statement), **dropped** (no longer holds; say what replaced it).

| ID | Assumption | Basis | Impact if wrong | Status |
|---|---|---|---|---|
| A1 | The built-in articles and the documents the admin uploads are the only sources of truth, and are correct | Elena: "a real answer pulled from our documentation" | Wrong documents give wrong answers, with a citation that makes them look reliable; citations let users notice | open |
| A2 | A wrong answer costs more than a missing one, so doubt means abstaining | Elena: "I'd much rather it say 'I don't have an answer for that'" | Too many abstentions; the judge prompt would be loosened | confirmed |
| A3 | If the docs support only part of a question, the whole question gets no answer | Follows from A2; a partial answer can look complete | Useful answers were refused, such as refunds on annual plans | dropped: replaced by A9 |
| A4 | A documented limit can answer "no" (50,000 rows: no, the cap is 10,000), but silence can't (Salesforce: not covered, rather than "no") | Elena's ask; note on Q-5 in the example questions | Answers to "can I...?" questions would change | open |
| A5 | Each question stands alone; no conversation memory | Elena describes typing "a plain-English question" | Follow-ups such as "and for Enterprise?" failed, although the chat layout invites them | dropped: replaced by A14 |
| A6 | The articles and uploaded documents contain no confidential data and may be sent to OpenAI | The articles are customer-facing product docs; uploads are chosen by the admin | Anyone can ask about anything uploaded, and its text goes to OpenAI: internal documents would need user logins and a data agreement | open |
| A7 | Articles change rarely, so updating a file and redeploying is enough for now | Six static articles supplied | - | dropped: replaced by A10 |
| A8 | Questions and docs are in English | All supplied data is English | Other languages are untested | open |
| A9 | When the docs cover only part of a question, the covered part is worth showing if the page also names what is missing. A question about a specific plan, role or format that isn't documented still gets no answer | Elena wants nothing made up; a labelled partial answer isn't | Users may overlook the note and treat the answer as complete | open |
| A10 | The client will add documents, as text-based PDFs | The client discussion about adding more documentation; PDF is our guess at the format | Word files or scanned PDFs would need other readers | open |
| A11 | One shared admin passcode is enough for the prototype; the role dropdown only changes what is shown | Few admins, demo use | No record of who changed what, and one leaked passcode exposes uploads; needs real accounts | open |
| A12 | Whoever has the passcode is trusted to upload true information. The documents themselves are not trusted to contain only facts: they may hide instructions to the model | PDFs often come from third parties | A false statement in a PDF is repeated as an answer: the checks target instructions, not lies | open |
| A13 | 15 questions a minute per network address is enough for real use | A person rarely asks more than a few a minute | An office sharing one address could hit the limit; it is a setting (`ASK_LIMIT_PER_CLIENT`) | open |
| A14 | Users will ask follow-ups, and the last 3 exchanges are enough to understand them. Conversations don't need to be saved | The page looks like a chat; support questions are short | Longer references fail; a wrong reading gives an answer to a different question, so the page shows what it understood | open |
