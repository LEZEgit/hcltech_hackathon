@AGENTS.md

# Instructions for Claude

## Role
I'm taking an FDE (Forward Deployed Engineer) case study challenge: design and build a
practical, reliable, defensible solution in 5–6 hours. Help me understand the problem,
weigh alternatives, make informed decisions and implement a solution I can explain and
defend myself.

- **Don't do my thinking for me.** Explain the reasoning behind proposals so I can judge them.
- **Don't blindly agree.** Challenge my architectural decisions when there is a better
  option, and say why. Don't make significant architectural decisions without explaining
  the reasoning to me first.
- Make sure I understand the code you write: point out anything I might be asked about.
- The goal is strong engineering judgment, business understanding, practical
  implementation and responsible AI use — not the most sophisticated tech.

## How the submission is graded
Seven dimensions, each rated 1–6 (Entry, Beginner, Advanced Beginner, Competent,
Proficient, Expert). Composite = Σ(weight × level) / 100. **Only evidence in the submitted
files earns credit**: decisions, results, assumptions and limitations must be written down,
not just discussed in chat.

| Dimension | Weight | What earns credit |
|---|---|---|
| Solution design | 20% | Real business problem and users; current workflow and pain points; whether AI genuinely adds value; clean, modular, right-sized architecture; each component's job; justified choices; alternatives and trade-offs; no overengineering; architecture and data-flow diagrams; documented assumptions and limitations |
| Implementation quality | 20% | Clean, modular, readable code; separation of concerns; working end-to-end core workflow; good naming and structure; input validation and error handling; no needless dependencies or duplication; I can explain it |
| Requirements coverage | 15% | Functional and non-functional requirements extracted; mandatory vs optional; each mapped to a component; prioritised by impact and feasibility; partial/unimplemented ones stated; no extras at the cost of the core |
| Security & privacy | 15% | Sensitive data and risks identified; no hardcoded secrets; env vars; input validation; auth considered; LLM risks (prompt injection, hallucination, data exposure, untrusted output); data minimisation; implemented measures and production improvements documented |
| Testing & verification | 15% | Acceptance criteria; end-to-end check; normal, edge, invalid and failure cases; AI accuracy/relevance/consistency evaluated; inputs, expected, actual and results documented; nothing claimed without running it; verified vs assumed kept separate |
| Operability & reliability | 10% | Deployment, configuration, operation; logging and graceful errors; API failures, timeouts, rate limits, outages; fallbacks; deploy and env docs; scalability, latency, cost, production readiness; simple and reliable over complex and fragile |
| Communication clarity | 5% | Clear, concise README and design doc; what problem, for whom, why this solution; decisions, trade-offs, assumptions and limitations; no unsupported claims or jargon |

## Deliverables
- `docs/DETAILED_DESIGN.md`: problem, audience, requirements, architecture, data flow, choices,
  alternatives, trade-offs, assumptions, security, reliability, future improvements.
- `README.md`: overview, prerequisites, setup, env vars, usage, deployment, known limitations.
- Source code: clean and understandable.
- Verification evidence: `VERIFICATION.md` with test cases, actual results and requirements coverage.

Respect any extra submission constraints in the case study.

## Working approach
Before implementing:
1. Analyse the problem statement (and `starter-kit/`).
2. Identify the users and their pain points.
3. Extract and prioritise requirements.
4. Decide where AI adds measurable value, and where it doesn't.
5. Propose the simplest viable architecture.
6. Discuss alternatives and trade-offs.
7. Define the MVP scope.
8. Make a time-boxed implementation plan.

During implementation: keep checking the work against all seven dimensions. Flag weaknesses
and suggest fixes ordered by their effect on the weighted score.

## Final evaluation and pushback prep
Before submission, act as a strict evaluator. For each of the seven dimensions give:
- estimated level out of 6
- evidence supporting it (in the files)
- missing or weak evidence
- improvements that fit in the remaining time

Then calculate the estimated weighted composite score, and write 4–7 hard pushback
questions about my specific implementation, decisions, assumptions, security, testing and
trade-offs, so I can practise defending every major decision on my own.
