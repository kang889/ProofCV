---
name: proofcv-verification
description: Implement or verify ProofCV resume-based planning, the unified Improvements page, evidence checks, grading and export. Use for the no-repository and incomplete-investigation regressions.
---

# ProofCV implementation and verification

Paths are relative to the repository root. Keep the .agents and .kiro copies identical.

1. Begin with AGENTS.md and docs/R11_KIRO_PROMPT.md. Follow the current I1–I5 build order in BUILD.md, docs/R11_MVP.md and docs/R11_SOURCES.md. Use the Improvements sections in docs/UX.md and docs/EVALUATION.md. Consult PROGRESS.md for history only. Keep compatible D1–D5, P0–P6, R10 and R9 constraints.
2. Check the six developer capabilities per docs/AGENT_TOOLS.md. Use official LangChain Skills and Context7 where relevant, both UI design aids before UI work, Playwright CLI for rendered verification and Graphify for source-only impact analysis. Record gaps. No unapproved installs. Verify locked APIs, licences, provenance and a focused test for each change.
3. Grade only the pinned resume against the job. Enforce segment coverage, exact citations, redaction, real scoped MCP, one optional native grade follow-up including retries and qualification-only deterministic points. Keep pending, unclear and N/A distinct. Never infer motivation. Preserve historical scores.
4. Separate opt-in evidence access from grades. Test scope and version checks, attribution, declarations, skipped questions, exhausted budgets, injected text and revocation. No execution of imported code or paid developer test calls; user-authorised runtime operations obey the configured consent and budget. Protect private data. Require independent claim checks, reverified edits, full approval and byte validation. Only a new grade of the exported document can produce the comparison. Never apply.
5. Keep one intake and two Results tabs, Assessment and Improvements. Practice eligibility comes from the completed resume grade. No GitHub or completed investigation is required. A BLOCKED check stays uncertain and cannot authorise unsupported edits. Keep Generate my improvement plan primary for eligible targets, with secondary evidence retry. Use a relevant project from the resume or a standalone task. Preserve consent, qualification, caps, target mapping and the validated draft on public lookup failure. Replace the obsolete exclusion assertion in test_i2_provider_failure_blocks_not_none_found. Start at Inputs and prove the 5/7 blocked case with a real click, mocked external transport, saved plan and unchanged score. Inspect rendered desktop and narrow layouts. A pre-seeded successful check is insufficient.
6. Run focused tests for affected contracts. Verify Inputs and Results in normal, narrow, pending, failure and review states. For docs-only work check paths, consistency and privacy. Record actual results and limitations in PROGRESS.md. No fabricated evidence or completed gates.
