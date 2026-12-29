# ProofCV — Kiro and Codex implementation handoff

Use this prompt for the next coding pass. The approved [I1–I5 build order](../BUILD.md#unified-improvements-implementation-order), [code and library map](R11_SOURCES.md#improvements-source-map), [Improvements design](UX.md#improvements) and [release gates](EVALUATION.md#improvements-release-gates) govern. The baseline [1065189](https://github.com/kang889/ProofCV/commit/1065189b04c9e2ee271b28f86a6225a839d74b4e) already has model-first planning. Repair and integrate it. Earlier three-tab prompts and resource-first designs are superseded.

```text
Implement and verify ProofCV I1–I5 in this checkout. Do the work end to
end. Preserve unrelated changes. Start with AGENTS.md and the local
proofcv-verification skill. Read BUILD.md (Unified Improvements),
PROGRESS.md, docs/R11_MVP.md, docs/R11_SOURCES.md (Improvements source
map), docs/UX.md (Improvements), docs/EVALUATION.md (Improvements release
gates), docs/DEMO.md and docs/AGENT_TOOLS.md. Check actual source
against the pinned baseline. For each change follow the named source,
locked library version, implementation steps and matching test.
Use the existing stack. Do not create new Markdown or a second app.

Reproduce the two failures with synthetic data before patching. Drive
the real Streamlit action with AppTest or the rendered browser. Before
the fix a ready sidebar can yield zero planning HTTP requests. Separately
force an interrupted investigation and inspect the saved gap and target
selection. Keep regressions for both. Report the actual observations.

I1. Fix qualification propagation first. Use ui.provider.qualification()
at event time. Pass the qualified _grade_provider into run_research
after checking the current run and snapshot. Forward qualification
through automatic investigation, proposed edits, answers, verification,
retry and export/regrade. Regrade from the revised snapshot. Keep
identity, expiry, consent, root limits and require_ready intact. Never
persist a qualification globally, bypass the guard or silently retest.
Preserve actionable errors. Only validated nonempty plans show success.

I2. In improve, investigate and research distinguish incomplete checks
from valid negative findings. Retry only the failed stage and affected
IDs, including legacy unchecked negatives. Preserve good edits, answers
and skips. Exclude pending, failed, skipped and supported components
from planning. Recompute eligible targets from the effective checked
grade. Respect revision, scope and attempt limits.

I3. Results has exactly two tabs in order, Assessment and Improvements.
Use the docs/UX.md wireframes and state table. One intake, no repeat
imports. Compose one compact card per requirement with one clear next
action. Resolve failed checks, ask a specific question, review a cited
edit or offer practice. Keep a single shared Generate my improvement
plan button for eligible gaps. Show actual progress and the best task
inline, with details collapsed. Remove generic advice and cross-tab
directions. Preserve preview, explicit approval, checked download and
comparison. Tab switches, expansion and reruns must preserve decisions
without triggering requests. Keep the screen readable at normal zoom.

I4. Retain the configured model and scoped MCP. Produce the concrete
activity before optional search. Validate project IDs and contribution
claims. Search separate allowed terms per intent and join results by
target, intent and observation. Never attach an arbitrary first hit.
Retain the validated activity if lookup fails. Show steps, estimated
effort, output, completion check and limitations. Keep private evidence
out of public queries. Plans and resources cannot change claims or
scores. Only regrade approved, checked document bytes on the same rubric.

I5. Run the focused gates in docs/EVALUATION.md. Use production provider
construction, readiness, serialization and persisted result. Mock the
external HTTP boundary with HTTPX MockTransport and use real local MCP.
An injected fake planner alone cannot prove this fix. Check valid,
expired and mismatched qualifications, partial checks, retry, empty
lookup, two distinct intents, stale state, no automatic spend and no
score or export mutation. Verify both normal intake and the demo.
Inspect the actual rendered UI with Playwright at the specified widths.
Record failures honestly and fix regressions within scope.

Use synthetic inputs only. No new installs, paid calls, live candidate
data, publishing or pushing without separate permission. Continue
independent work if a tool is unavailable. Update existing PROGRESS.md
with files, source references, commands, results, costs and open gates.
Report what failed before, what now passes and what remains untested.
A mocked run cannot certify the live provider.
```
