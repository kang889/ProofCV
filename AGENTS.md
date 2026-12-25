# ProofCV coding agent instructions

## Source of truth
- Start with [BUILD.md](BUILD.md) and [PROGRESS.md](PROGRESS.md). Execute the next incomplete phase for scoped requests; when the owner requests the entire MVP, proceed sequentially through P0–P5, completing each gate before advancing. Stop only for a genuine blocker; continue independent feasible work.
- **Current next iteration: [docs/LIVE_PROVIDER_MIGRATION.md](docs/LIVE_PROVIDER_MIGRATION.md) (R5), owner approved, pending.** R4.1 extraction and R4.3 recovery passed, but R4 live gates remain open. R5 supersedes R4's free-only acceptance target: use an explicitly authorized official OpenAI Responses API configuration, native strict structured assessments, real MCP tool-result follow-up and independent verification. First pass the minimal synthetic vertical slice, then current full smoke and 17-criterion scale test. No broad rebuild, skill/feature expansion, free-model shopping, silent paid/demo fallback or mock-as-live claim. If credentials/paid opt-in unavailable, complete feasible work and report pending live gate. [R4 contract](docs/LIVE_AGENT_RECOVERY.md) still governs extraction/recovery/security.
- For UI read [docs/UX.md](docs/UX.md); for tests/metrics read [docs/EVALUATION.md](docs/EVALUATION.md); for Codex/Kiro tools read [docs/AGENT_TOOLS.md](docs/AGENT_TOOLS.md).
- Read repo-local proofcv-verification skill under .agents/skills or .kiro/skills as applicable; it points back to source-of-truth docs.

## Mandatory development skills and tools
- Check the six external capabilities at P0 and use each where relevant: official LangChain Skills, Context7, UI/UX Pro Max, Frontend Design, Playwright CLI and Graphify, plus the repo-local proofcv-verification skill. Exact official sources, setup and usage gates in [docs/AGENT_TOOLS.md](docs/AGENT_TOOLS.md).
- Use LangChain Skills and Context7 for version-compatible agent architecture/API implementation; use UI/UX Pro Max and Frontend Design together before building UI; use Playwright CLI to exercise and visually inspect the actual UI; use Graphify selectively on source code for architecture/impact analysis and focused test selection. Never index candidate data, private evidence, exports, secrets or traces into developer tooling.
- Check availability and version; if missing, report the requirement and official setup, ask the owner for any installation/authentication needed, continue independent work, never claim unavailable capability was used. Do not install without the owner's consent. Record actual invocation/output, decisions and limitations in PROGRESS.md.
- These are development aids, not runtime dependencies; do not add framework bloat or run tools merely to tick boxes. ProofCV's approved UX, evidence, privacy and test boundaries take precedence over generic skill suggestions.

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
