# ProofCV

Evidence-verified resume tailoring for technical job applications.

ProofCV is a planned local-first agentic application that turns a candidate's master resume, portfolio, selected repositories and supporting evidence into a job-specific resume and an auditable requirements report. It investigates claims before drafting them, distinguishes project functionality from personal contribution, and abstains when evidence is insufficient.

## Project status

**Design and implementation planning.** The application has not been implemented or benchmarked yet. All evaluation thresholds are acceptance targets, not measured results.

## Core flow

1. Import candidate evidence and a job description.
2. Extract and review required/preferred qualifications and eligibility constraints.
3. Investigate the candidate's evidence using read-only MCP tools and a bounded LangGraph agent.
4. Calculate transparent candidate-fit and resume-coverage scores.
5. Compose only supported, role-relevant resume claims.
6. Verify claims, review changes, then export PDF/DOCX and a separate evidence report.

The system does not guarantee ATS acceptance or interview probability and never submits applications automatically.

## Start here

- [BUILD.md](BUILD.md) — implementation contract, architecture, interfaces, guardrails, phases.
- [docs/UX.md](docs/UX.md) — screen design, visual and usability requirements.
- [docs/EVALUATION.md](docs/EVALUATION.md) — labelled fixtures, metrics, baselines, acceptance gates.
- [docs/AGENT_TOOLS.md](docs/AGENT_TOOLS.md) — Codex/Kiro skills, MCP tooling and scoped testing workflow.
- [AGENTS.md](AGENTS.md) — instructions for coding agents.
- [PROGRESS.md](PROGRESS.md) — implementation status and evidence log.

## Privacy

This public repository must contain only synthetic, redacted, or explicitly public examples. Real resumes, contact details, access tokens, private repository contents, model traces and generated application documents belong in local ignored storage. The user selects the repositories and approves the final document.
