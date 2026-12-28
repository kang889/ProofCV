# ProofCV R11 — Kiro and Codex handoff

**Latest owner-approved implementation task (2026-12-28): replace the Build skills resource-first engine with the corrected model-first D3/D4/D5 contract.** [BUILD.md](../BUILD.md#r11-completion-amendment--product-dashboard-and-evidence-grounded-skill-development) is the source of truth. D1/D2 initial dashboard and assessment/improvement are present; do not rewrite them. No new Markdown, paid developer calls, installs or release/publication. This handoff is not permission for the documentation change to run code or spend.

```text
Implement the corrected R11 D3/D4 Build skills AI planner and D5
acceptance in BUILD.md from latest main. Execute, not another proposal.
Read AGENTS.md and the repo-local proofcv-verification skill first, then
BUILD.md, PROGRESS.md, docs/R11_MVP.md, docs/R11_SOURCES.md,
docs/UX.md, docs/EVALUATION.md, docs/DEMO.md, docs/AGENT_TOOLS.md.
Corrected D3/D4/D5 supersede conflicting earlier resource-first rules.
Keep D1/D2 single-submit, exact three Results tabs, R9/R10 grading,
frozen rubric, attribution, independent verification, approval/export,
root caps and privacy. No new MD or framework or provider/model switch.
Use locked versions and actual existing implementation/library links.

P0 AUDIT THE DEFECT:
  Baseline 16887a5:
  research.py::terms_for_targets truncates pooled labels to five words;
  _research_loop performs predetermined MCP calls without a live model;
  _build_recommendations is a fixed template gated on source hits and
  does not bind an applicable candidate project. results.py renders
  No matching public resources as a dead end. test_skill_research.py
  lets no_results pass positive fixture and self-compares source IDs.
  Inspect current source, do not trust previous completion statements.
  Demonstrate old long-label query behavior with synthetic fixture.
  Preserve working assessment/improvement and existing typed schemas,
  storage, model provider, scoped real MCP, catalog/GitHub adapter.

D3 MODEL-FIRST PLANNER:
  One explicit Get my improvement plan event, configured qualified
  provider consent/cost, no extra uploads or auto-run upon tab/rerun.
  Build minimal redacted target/component/project context from frozen
  effective current grade and completed candidate investigation. Known
  verified relevant skills/project functionality and opaque authorised
  local project ref, attribution caveats; no full resume, posting, PII,
  identities, private repo paths, raw source text or secrets in packet.
  Do not infer lack from missing evidence. Exclude formal eligibility,
  credential/experience minima, personality/preferences from projects.
  Up to 3 target components, required before preferred.
  First call Provider.structured with strict wire (native OpenAI) plus
  domain validation, produce 1–3 ranked concrete plans even if no repo
  or no source. Include precise tasks, why, artifact/checks, bounded
  estimated time/difficulty, limitation, relevant project ref if known,
  and safe model-selected discovery intents. No fabricated URLs, course,
  source or credential claims. Persist validated draft before any lookup.
  Use actual existing qualified provider/service and root ledger (not a
  fresh direct SDK or synthetic live result). Expand model-generated
  safe concepts per intent (max 5 short generic terms per intent,
  up to 2 intents), validate/normalize/allowlist IDs; not the first five
  job words, no PII or arbitrary queries. Model selects tool/kind/terms,
  executes actual scoped public research MCP over stdio, optionally
  chooses observed IDs to read. Retain tools and GitHub/catalog HTTPX
  safeguards, verify scope and real observed IDs, handle error status;
  only sanitized generic terms/public IDs enter external requests.
  Validate final model enrichment using safe observation fact IDs and
  map canonical URLs locally. A valid draft survives empty, inaccessible,
  rate-limited or failed searches, exhausted enrichment allowance, or
  invalid final. Label AI-generated plan — references not verified.
  If model itself fails, actual safe error and targeted retry, no fake
  plan or generic template. Persist separate generation and lookup
  statuses and version prompt/stale old plans. Additive JSON/schema only.
  Caps: <=3 targets, <=2 searches + <=2 reads, <=4 MCP, <=8 HTTP,
  <=3 model attempts incl retries/final, <=30s, tighter existing root
  ceilings and must reserve mandatory verification/regrade first.
  When only one attempt available, prioritize draft over enrichment;
  no duplicate spend, stale acceptance or budget reset. Real MCP scope
  only three public tools, no arbitrary URL, no private data; no source
  text instructions, code execution, copying curricula, or fabricated
  trace. Hosted Responses web_search OPTIONAL only if exact current
  model/locked SDK supports and separate approval/cost accounting;
  sanitized stand-alone public context, actual citation annotations,
  within same cap. Do not switch model or assume capability; core planner
  and MCP path must work without hosted broad search.

D4 USER VALUE:
  Model chooses feasible extension of actually applicable selected
  work, original standalone project, noncoding practical task, credible
  external activity or study. Distinguish evidence and future learning,
  avoid generic template tasks, no repo requirement, never claim
  ownership or employment/compliance/eligibility from practice.
  One best activity + <=2 alternatives. Per card: title, exact gap(s)
  and current result, why personalised, difficulty, labelled estimate
  (published only when observed), 3–5 concrete steps, artifact and >=2
  completion checks, gap-specific limitations, actual observed sources
  with canonical clickable links/access labels where available.
  Hydra-like fixture: relevant existing simulator could extend with
  synthetic trade-to-settlement reconciliation; missing/duplicate/
  mismatch records, exception report, known expected output and tests.
  SGX/CDP primary materials, pandas.merge and Forage Operations actual
  links from source ledger where observed; not a hardcoded response,
  regulatory expertise guarantee or professional custody experience.
  Also handle nontechnical tasks and no-repo users. Source unavailable
  must still yield useful AI plan. No generic static "build an example"
  fallback in Improve resume, link to Build skills instead.
  Follow UX.md: clear one-column native Streamlit cards, normal zoom,
  Get my improvement plan; truthful planning/checking progress, clear
  independently reported source status, optional local checklist only
  (no scoring/IO/progress system), simpler source details collapsed.
  Never import learning links/checklists/plan into candidate evidence,
  resume claims, approval or score. No projected points. Completed
  actual work returns via normal Edit inputs / assessment path only.

D5 PROVE IT:
  Replace permissive tests, do not accept ready OR no_results for valid
  model-positive cases. Extend actual test_research_unit.py,
  test_skill_research.py, test_r11_mcp.py, test_workspace_ui.py and
  test_r11_e2e.py; correct source IDs BEFORE/AFTER snapshot comparison,
  test approval/export bytes and frozen rubric unchanged. Test actual
  injected live-route Provider.structured and model choices (native
  strict wire and supported compatibility route, no credentials),
  controlled demo scripted and clearly labelled, real stdio with test
  child MockTransport for public tool calls. Validate long multi-gap
  Hydra-like fixture, distinct technical/nontechnical outputs, no repo,
  zero matches, network failure/429, malformed/injected/foreign IDs,
  model refusal/quota/timeout and invalid final (preserve draft),
  insufficient budget, stale/duplicate/refresh/tab/checklist no IO,
  all-met/no targets. No fabricated citations, source access or
  score gain. Validate true project-to-gap/task mappings and steps using
  held-out case contracts, distinguish scripted coverage vs real quality.
  Use focused locked uv tests first, e.g.
  uv run --locked --no-sync pytest -q tests/unit/test_research_unit.py tests/integration/test_skill_research.py tests/integration/test_r11_mcp.py tests/integration/test_workspace_ui.py tests/integration/test_r11_e2e.py
  Add impacted provider/budget/score/export tests if touched; full core
  once only when cross-cutting release gate warrants. Use relevant
  mandated development skills if installed; no unapproved installs.
  Render actual UI with Playwright CLI if available at desktop 1440x900,
  mobile 390x844, 320 CSS px and 200% zoom/keyboard; inspect normal,
  zero-source plan and actual model-error state. AppTest alone is not
  visual verification. No live paid call without fresh explicit
  allowance; preserve demo with actual scoped MCP/grade/export.
  No new runtime deps/provider switching or unrelated refactor.

Update existing PROGRESS with actual baseline findings, changed
symbols, source/test references, actual commands/counts, browser and
live status, blockers and spend. Align README/DEMO with shipped
behavior only. Do not claim live quality or passing visual tests
without evidence, or stop at a UI-only change. Complete feasible
gates and clearly identify genuinely blocked validation. No push
runtime changes unless owner requests.
```
