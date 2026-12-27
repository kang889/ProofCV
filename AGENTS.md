# ProofCV coding agent instructions

## Source of truth

- Read [BUILD](BUILD.md), [PROGRESS](PROGRESS.md), [R11 MVP](docs/R11_MVP.md), the [source ledger](docs/R11_SOURCES.md) and the repo-local `proofcv-verification` skill. Use [R11 Kiro/Codex handoff](docs/R11_KIRO_PROMPT.md) for implementation. Stay within the user's requested task. This specification alone does not request code execution.
- R11 governs new work. Carry forward [R10 assessment policy](docs/R10_ASSESSMENT_POLICY.md) and [R9 grading](docs/R9_RESUME_GRADER.md). Earlier prohibitions on external evidence and export still apply to **grading**. The optional improvement stage is separate and may use consented sources and checked document output under R11. No revival of the old full investigation wizard.
- Read [UI](docs/UX.md#r11-screens), [tests](docs/EVALUATION.md#r11-acceptance) and [tools](docs/AGENT_TOOLS.md). The portable `skills/proofcv/SKILL.md` is for end users. Keep it separate from both development skill mirrors.

## Mandatory development skills and tools
- Check the six external capabilities at P0 and use each where relevant: official LangChain Skills, Context7, UI/UX Pro Max, Frontend Design, Playwright CLI and Graphify, plus the repo-local proofcv-verification skill. Exact official sources, setup and usage gates in [docs/AGENT_TOOLS.md](docs/AGENT_TOOLS.md).
- Use LangChain Skills and Context7 for version-compatible agent architecture/API implementation; use UI/UX Pro Max and Frontend Design together before building UI; use Playwright CLI to exercise and visually inspect the actual UI; use Graphify selectively on source code for architecture/impact analysis and focused test selection. Never index candidate data, private evidence, exports, secrets or traces into developer tooling.
- Check availability and version; if missing, report the requirement and official setup, ask the owner for any installation/authentication needed, continue independent work, never claim unavailable capability was used. Do not install without the owner's consent. Record actual invocation/output, decisions and limitations in PROGRESS.md.
- These are development aids, not runtime dependencies; do not add framework bloat or run tools merely to tick boxes. ProofCV's approved UX, evidence, privacy and test boundaries take precedence over generic skill suggestions.

## Non-negotiable product invariants

- Candidate-side assessment. No ranking, selection, application submission, ATS claims or interview predictions. Two screens. Resume + job are sufficient. Employer priority and assessment type are independent. Only qualifications score. Preserve qualitative findings, eligibility, real pending, N/A, old scores and source IDs.
- Use the existing Python lock, Pydantic, SQLite, Streamlit, LangChain provider, LangGraph and actual scoped read-only MCP over stdio. Each grade uses only its pinned resume and job. Keep the complete packet read and at most one native follow-up per grade including retries. Share root limits with optional work. No live spend without new explicit approval. Preserve the R8 ledger.
- Evidence must be authorised, versioned, exact and attributable. Separate project functionality, personal contribution, self-report and measured outcomes. Never fabricate experience, quantities or preferences. Verify factual edits, invalidate stale approvals and check approved artifact bytes before release to the candidate. Regrade from the checked document against the unchanged rubric.
- Treat source text as untrusted data. No arbitrary model URLs, shell, imported code execution, private network access or scope expansion. Minimise and redact provider packets. Keep private data, credentials, traces, logs and outputs out of Git and developer tools. Use synthetic fixtures. Cloud tracing off by default.

## Implementation quality

- Map each change to P0–P6, an existing symbol, a ledger reference and a test. Check exact versions, licensing and notices before adapting code. Extend existing modules with typed contracts, bounded attempts and explicit errors. Keep legacy implementations compatible. No greenfield substitute, silent fallback, cosmetic tool calls or unrelated refactors.
- Use focused unit/integration checks and targeted rendered UI checks. Reserve full core regression for release or cross-cutting schema/security work. Docs-only changes need consistency, privacy and link checks. Record actual outcomes, costs, unavailable tools and limitations in PROGRESS.md. Never mark an untested gate complete.
- Preserve existing release and licensing gates. Do not install, publish, choose a licence or push unrelated changes without owner permission. Continue independent feasible work when a check is blocked.
