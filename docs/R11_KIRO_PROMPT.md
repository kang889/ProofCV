# ProofCV — Kiro implementation handoff

**Active task.** Implement [I1–I5](../BUILD.md#unified-improvements-implementation-order). Use the [decision table](R11_MVP.md#product-decision), [pinned code and libraries](R11_SOURCES.md#improvements-source-map), [wireframes](UX.md#improvements), [test matrix](EVALUATION.md#improvements-release-gates) and [demo](DEMO.md). This is the coding request for a checkout containing these instructions. Earlier progress reports describe historical behaviour.

```text
Implement and verify the approved ProofCV Improvements workflow now.
Read AGENTS.md, .kiro/skills/proofcv-verification/SKILL.md, BUILD.md
(Unified Improvements implementation order and D3/D4), docs/R11_MVP.md,
docs/R11_SOURCES.md (Improvements source map), docs/UX.md (Improvements),
docs/EVALUATION.md (Improvements release gates), docs/AGENT_TOOLS.md,
docs/DEMO.md and the top of PROGRESS.md. Follow the current contract.
Check your working tree, preserve unrelated work and inspect current
functions against 936d0fb. Reuse the linked source and locked libraries.
Implement the changes in code and tests. Do not write another proposal.

FIRST reproduce the retry-only 5/7 screen. In test_r11_improve.py
test_i2_provider_failure_blocks_not_none_found currently excludes the
target. Replace that obsolete assertion with two independent assertions.
The evidence stays BLOCKED and unchecked with no unsupported edit.
The scored resume component stays eligible for a practice plan.
Keep the existing completed SQL fixture as a control. Add a new test
starting at normal Inputs with no repo. Cover an interrupted evidence
check too. Show the regression fails for the intended reason.

I1. Derive eligible skills from the effective complete resume grade.
Change research.build_skill_targets and its callers. No selected repo,
missing evidence session, UNCHECKED, BLOCKED, legacy unchecked negative,
or inaccessible source may gate an eligible resume-based plan. Keep
eligibility, personality, preferences, met items, pending grades and
already supported components out. Preserve human choices.

I2. Make evidence verification independent. Handle tool errors, missing
terminal calls and native final responses explicitly. Keep incomplete
outcomes uncertain. Retry only failed selected work. Keep identity,
qualification, redaction, consent, root budgets and revised regrade.
Never silently retest, pay, change a score or approve a fabricated edit.

I3. Render the exact before/after hierarchy in docs/UX.md. Results has
Assessment and Improvements. Keep one card per requirement and exactly
one shared Generate my improvement plan action for eligible targets.
Retry evidence check is secondary. Do not make users retry or add GitHub
to get advice. Remove repeated warnings, duplicate buttons, technical
clutter and unrelated first-recommendation fallback. Keep verified edit
review, approval, checked download and comparison working independently.

I4. Build context from grounded resume project facts as well as optional
authorised evidence. Use stable local project IDs. Prefer a relevant
extension, otherwise a standalone exercise. Never hardcode TradeStress.
Use the qualified structured model. Show why, effort, 3–5 steps, output,
two measurable checks and a limitation. Save the valid draft before
optional scoped MCP lookup. No results or failed lookup must retain the
task. Never invent references, personal experience or future points.

I5. Run focused tests for affected paths. Use real UI actions, production
provider guards, HTTPX mock transports, real local MCP and a temporary
store. Verify actual model request, saved plan, visible content and
unchanged score. Exercise the no-project control, partial failures,
review, expired model, narrow layouts, reruns and export. Check the
rendered app with Playwright at the specified sizes. Compare synthetic
before/after screenshots to docs/UX.md and fix discrepancies.
Do not sign off on mocked service calls or a button-only assertion.

Work through failures until all feasible gates pass. No new Markdown,
installs, paid calls, private data, commit or push without separate
approval. Keep going on independent tasks when a tool is unavailable.
Record changes, commands, baseline failure, tests, browser evidence,
costs and open gates in existing PROGRESS.md. State which checks were
mocked, rendered or live. Do not claim visual or live acceptance without
the corresponding evidence.
```
