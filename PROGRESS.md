# ProofCV progress

Status: design and implementation planning complete; implementation not started.

## Phase gates

- [ ] P0 Foundation: package, locks, schemas, config, SQLite and mock provider.
- [ ] P1 Ingest and searchable immutable evidence.
- [ ] P2 Requirements and bounded agent with actual MCP transport.
- [ ] P3 Deterministic scoring, draft, verifier, approval.
- [ ] P4 Export + readable UI and focused browser QA.
- [ ] P5 Comparative evaluation, actual results and synthetic demo.

## Decisions
- Local-first and candidate-side tool; no auto-submission or public private-data storage.
- Single bounded investigator + controlled graph, independent verification/Python policy, separate candidate fit and resume coverage.
- Current APIs confirmed/pinned during P0; official references in BUILD.md and AGENT_TOOLS.md. No provider selected or credentials configured.
- Streamlit restrained editor direction per UX.md; no UI implemented.
- Synthetic acceptance targets defined in EVALUATION.md, no metrics achieved yet.

## Evidence and change log

2026-12-24 — Initial approved design and documentation. Researched direct official references/open-source examples including ALCE, LangGraph/MCP, GitHub permalinks, SQLite FTS5, ATS formatting, accessibility, agent skills and Playwright. No software installed, app runnable or test results claimed. Private RepoAgent integration unverified/optional.

2026-12-24 — Owner requires all six development capabilities where relevant: LangChain Skills, Context7, UI/UX Pro Max, Frontend Design, Playwright CLI and Graphify plus project-local verification skill. Added official UI/UX Pro Max and Graphify references and per-phase tool/UX gates; full-MVP build may continue P0–P5 sequentially. No external software installed or skill invocation claimed by this documentation update. Implementation gates remain pending.

Future entries: date, phase and files changed, sources followed, tool/skill actually invoked and decision, exact commands, outcome/pass/fail/skip, evidence paths (synthetic/redacted), limitations or decisions, next gate.
