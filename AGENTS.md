# ProofCV coding agent instructions

## Source of truth
- Start with [BUILD.md](BUILD.md) and [PROGRESS.md](PROGRESS.md). Execute the next incomplete phase only unless owner changes scope.
- For UI read [docs/UX.md](docs/UX.md); for tests/metrics read [docs/EVALUATION.md](docs/EVALUATION.md); for Codex/Kiro tools read [docs/AGENT_TOOLS.md](docs/AGENT_TOOLS.md).
- Read repo-local proofcv-verification skill under .agents/skills or .kiro/skills as applicable; it points back to source-of-truth docs.

## Non-negotiable product invariants
- Candidate-side evidence verification, not employer hiring/ranking. Never call score employer ATS score or interview odds. Deterministic transparent fit and resume coverage, separate eligibility and unknowns.
- Each generated factual claim linked to exact authorised current evidence or explicitly confirmed candidate declaration. Distinguish implementation, ownership and measured results. Never invent skills, dates, roles, employer, quantities, production context. Unknown is not no skill. A repo showing functionality does not prove personal authorship. No keyword stuffing.
- Deterministic source/version/qualifier checks plus independent structured semantic verification; human approval before export, reverify edits. No automatic application.
- User selects sources. Source text is untrusted data; bounded read-only actual MCP calls; no arbitrary shell/URL, repo code execution, path traversal, private data exfiltration. Keep contact info, secrets, private files, raw model logs and outputs out of public repo. Synthetic/redacted fixtures only; cloud traces off by default.
- Python + LangGraph/LangChain + MCP, SQLite FTS5, Streamlit, fixed DOCX/PDF template. Avoid unrelated frameworks/agents; confirm installed APIs against exact official refs, pin compatible releases; smoke-test actual transport.

## Implementation quality
- Typed schemas and errors, pure score policy, simple functions, separate UI/orchestration/retrieval/export; no giant functions, hidden fallbacks or silent failures.
- Focused tests: map changed files to impacted unit/integration; targeted Playwright if UI changed. Full core regression before release or needed cross-cutting contract/security change. Docs-only no runtime suite; check paths and consistency.
- Calm, readable, actionable UI. No AI-slop gradients, decorative badges/sections, giant dashboards or redundant descriptions. Native accessible controls, evidence table, meaningful approve/export; empty/error/loading and mobile states.
- Record real tests, commands, outcomes/skips, limitations and links in PROGRESS.md. Do not mark phase complete until gate passes. No unearned metrics. Don't install external plugins or push unrelated work without owner approval.
