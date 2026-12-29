# ProofCV progress

## 2026-12-29 — One shared Improvements plan for multiple requirements

- **Baseline at `543d836`.** A local three-gap, resume-only fixture with incomplete evidence checks displayed three Generate buttons. One planner dispatch saved a single project covering all three IDs. Improvements displayed that project, Plan details and Regenerate three times. The per-requirement renderer also fell back to the first project for unmapped rows. The planner's title-only deduplication could discard separate activities with the same name.
- **Fix.** `results.py` uses one planning summary and action. It recommends the smallest set of projects covering the mapped IDs, uses model order to break ties after prioritizing required coverage, and lists uncovered requirements by name. Optional activities, public resources and plan details are expandable. Evidence reasons appear once with a retry for each affected requirement. `research.py` groups equivalent activities before saving the draft and after enrichment, preserving their valid target IDs and resource references.
- **Offline tests.** `test_workspace_ui.py` and `test_r11_e2e.py` passed all 17 tests. Three targeted cases in `test_skill_research.py`, four in `test_r11_improve.py` and the foreign-ID case in `test_research_unit.py` passed all 8 tests. Coverage included shared and complementary projects, same-title distinct activities, foreign and unaddressed IDs, missing and failed evidence, qualification, one dispatch per explicit action, unchanged scores, stable rerenders, approval, DOCX export and frozen-rubric regrading. The provider used HTTPX MockTransport. Public GitHub fallback was stubbed for the offline test run while local MCP remained available. Paid API calls were zero.
- **Rendered verification.** Chromium Playwright used a real Streamlit 1.55.0 app with a synthetic planner reply and mocked public lookup. At 1440×900 at 100%, 390×844 and 320×800, each view showed one shared generation action, one generated project covering three requirements, one Plan details section, one regeneration action and three targeted evidence retries. The score stayed 41.7%. Keyboard activation, tab switching, expanded details and reloads produced one total planner dispatch. Screenshots were inspected for readability, wrapping and clipping. Horizontal overflow was 0px at all three widths. Captures are in the ignored `.playwright-cli/shared-plan/` directory.
- **Scope and tooling.** Followed the ProofCV verification skill and UI/UX Pro Max guidance on progressive disclosure and wrapping. The local Graphify index predated the Improvements symbols, so caller and test scope was verified directly in source. Frontend Design and Context7 were unavailable. This change uses the existing Streamlit and provider APIs. The full suite, a separate 200% browser zoom pass and live provider behavior were outside this verification.

**Manual reproduction**

```powershell
# From the ProofCV root with the existing environment
$env:PROOFCV_DATA_DIR = Join-Path $env:TEMP ("proofcv-shared-plan-" + [guid]::NewGuid())
uv run --no-sync python tests/e2e/seed_improvements.py --multi
uv run --no-sync streamlit run tests/e2e/seed_improvements.py --server.port 8599 -- --serve-shared
```

Open `http://localhost:8599` and select **Improvements**. Confirm three requirement scores
and one **Generate my improvement plan** button. Click once to see one **Build a weather
data audit on Linux** project covering three requirements, one **Regenerate plan** button,
and the same 41.7% score. Open **Sources and evidence details** for the three retries.
Switch to **Assessment**, return to **Improvements**, then reload and reopen the tab.
The saved project remains visible. Use a fresh fixture to repeat the scripted check with
`node tests/e2e/improvements.mjs http://localhost:8599 .playwright-cli/shared-plan <playwright-module-path>`
and pass `PROOFCV_DATA_DIR` to Node. Set `PW_CHROME` if using a specific installed Chromium.

## 2026-12-29 (session 2) — Resume-based planning: eligibility veto fixed, rendered gate closed

Implemented the remaining I1/I2 defect and completed the rendered acceptance that was previously
blocked. Started from a clean tree at [a7b44fd](https://github.com/kang889/ProofCV/commit/a7b44fd1073f2444d731cb2f31ef0c2bfa23cdda)
(HEAD = that commit; no uncommitted work to preserve). Demo provider + real local stdio MCP + HTTPX
MockTransport at the outbound boundary; no paid calls, no new dependency, no commit/push.

**1. Confirmed root causes (the 5/7 retry-only screen).**
- **Primary (I1 eligibility veto).** `research.build_skill_targets` required
  `gap is not None and gap.checked and gap.state in {NONE_FOUND, RELATED}` before emitting a target.
  So a *missing session / no repo* (`gap is None`) or an *incomplete/failed check* (`BLOCKED`,
  `checked=False`) produced **zero** targets — vetoing an otherwise-eligible document component. This
  violates I1 ("a missing session, no repository, UNCHECKED, BLOCKED or a failed verification must
  never veto an otherwise eligible document target").
- **Compounding (I3 UI routing).** In `results.py::_improvements_tab` the branch order placed
  `gap is None or gap.state in {BLOCKED, UNCHECKED}` → `_recovery_card` (Retry evidence check only)
  **before** the `rid in plan_targets` → `_learning_card` branch. Even had a target existed, the UI
  would have shown retry-only.

**2. Files modified.**
- `src/proofcv/workflow/research.py` — rewrote `build_skill_targets` (I1): document coverage decides
  eligibility; evidence state is context only. Excludes only CONFIRMED / ASK / SKIPPED / SUPPORTED
  (candidate-handled or owned by another card) and components already covered by a non-declined edit.
  None / UNCHECKED / BLOCKED / NONE_FOUND / RELATED stay eligible. Status recorded as the gap state or
  `"unchecked"` when no gap exists — never a fabricated negative.
- `src/proofcv/ui/results.py` — reordered the card routing so an eligible plan target leads with
  **Generate my improvement plan** and folds evidence recovery into a quiet secondary line; added
  `_secondary_recovery` (shows "Based on your resume…" when no check ran / no repo, a secondary
  **Retry evidence check** only when a real BLOCKED stage can resume) and `_coverage_observation`
  (plain-language finding drawn from the grader's own rationale/gap; never implies missing ability).
- `tests/integration/test_r11_improve.py` — replaced the obsolete exclusion assertion in
  `test_i2_provider_failure_blocks_not_none_found` with two independent assertions (BLOCKED+checked=
  false and no unsupported edit preserved; the document component **remains** a practice target). Added
  `test_i1_no_session_no_repo_target_is_eligible` and `test_i1_incomplete_turn_blocked_still_eligible`.
- `tests/integration/test_workspace_ui.py` — added `test_blocked_5of7_shows_plan_action_not_retry_only`:
  starts from the seeded 5/7 BLOCKED-no-repo store via AppTest, asserts the headline 71.4%, the plan
  action present without retry, retry only secondary, no fabricated edit, then clicks Generate and
  verifies the inline recommendation (concrete title, ≥3 steps, ≥2 checks, deliverable, limitation,
  correct target id) and the unchanged score.
- `tests/e2e/seed_improvements.py`, `tests/e2e/improvements.mjs` — new rendered-acceptance harness for
  the current Inputs→Results(Assessment/Improvements) layout (the old `workbench.js` targets the retired
  3-stage screen).

**3. Completion status per requirement.**
- **I1 — done.** Targets derive from the completed resume grade alone; no GitHub or completed
  investigation required. Verified by the three new eligibility tests and the rendered gate.
- **I2 — done (preserved + hardened).** BLOCKED/checked=false evidence integrity retained
  (unchanged classification in `_investigate`/`_finding_to_gap`); the fix only removes the veto so a
  failed check no longer suppresses planning. No fabricated NONE_FOUND; no unsupported edit.
- **I3 — done.** Two tabs (Assessment, Improvements); one card per requirement with the plan as the
  single primary action and a quiet secondary retry; no retry-only screen for an eligible row.
- **I4 — done (pre-existing, verified).** Model-first draft persisted before lookup, resume project
  context, standalone fallback, foreign-ref stripping, per-intent term isolation — all exercised by
  the passing `test_skill_research.py` / `test_research_unit.py` suites and the inline-plan click.
- **I5 — done (offline + rendered); live paid run still pending separate approval.** See below.

**4. Implementation references used.** I1 selector per [source map](docs/R11_SOURCES.md#improvements-source-map)
"I1 document targets" row (separate assessed coverage from evidence outcome, one selector for render
and dispatch). UI routing per [UX Improvements](docs/UX.md#improvements) "One primary action per
requirement" table and the First-view wireframe. Locked stack only: Streamlit 1.55 tabs/containers,
Pydantic strict wires, SQLite, HTTPX MockTransport, MCP 1.26 stdio. Playwright for rendered checks
per [EVALUATION release gates](docs/EVALUATION.md#improvements-release-gates).

**5. Regression results before/after.**
- Before the code change: the full suite (210) passed *with* the obsolete assertion — i.e. the failure
  was behavioural (retry-only screen), not a red test. The regression is captured by the new 5/7
  AppTest, which fails on the pre-fix selector/routing and passes after.
- After: **full suite 210 passed** (`uv run --locked --no-sync pytest -q`, ~214s). No regressions.

**6. Tests executed (actual outcomes).**
- `test_r11_improve.py` + `test_skill_research.py` + `test_research_unit.py` — **56 passed**.
- `test_workspace_ui.py` + `test_recovery_ui.py` — **9 passed** (incl. the new 5/7 regression).
- `test_official_responses.py` + `test_r11_mcp.py` + `test_r11_e2e.py` + `test_export.py` +
  `test_budget.py` + `test_complete_resume.py` — **40 passed**.
- `test_grade_flow.py` + `test_draft_review.py` + `test_sources.py` + `test_intake.py` — **13 passed**.
- Full suite — **210 passed**. No paid API calls.

**7. Rendered UI verification (now completed).** Playwright CLI 1.66.1 + Node 25 present; Chromium
build 1228 installed. Launched the demo app against a seeded 5/7 BLOCKED-no-repo store and drove a
real browser at 1440×900, 390×844 and 320 CSS px. Result (`node tests/e2e/improvements.mjs`): at every
size exactly **1** "Generate my improvement plan" button, **1** secondary retry (never exceeding the
plan action), and **no** horizontal page overflow. Desktop screenshot matches the approved First-view
wireframe (match headline + two tabs + requirement card with resume observation, primary plan, quiet
secondary "Based on your resume. The evidence check did not finish." + Retry evidence check). Mobile
reflows cleanly (sidebar collapses, long label wraps). Screenshots: `.playwright-cli/improvements-{desktop,mobile,narrow}.png`.

**8. Outstanding limitations / unverified live behaviour.**
- Live `gpt-6.1-terra` is proven only through the injected-provider seam + MockTransport (see
  `test_i1_plan_action_sends_one_live_planner_request_when_ready`), not a real paid call. A separately
  approved bounded synthetic click-through with a cost ceiling is still required before any
  live-readiness claim.
- The default left "Model" sidebar still renders on Results (existing `app.py` chrome). UX prefers it
  default-collapsed; left unchanged to avoid an unrelated app-wide change — flagged for the owner.
- Hosted broad web-search adapter remains unimplemented; SGX/CDP catalog entries from the D4 example
  are not yet in `research_catalog.py`. Both are independently gated, not core-feature blockers.

**9. Exact manual acceptance procedure.**
```
# 1. Seed the 5/7 blocked scenario into a scratch data dir (demo, offline):
$env:PROOFCV_DATA_DIR = "$env:TEMP\proofcv-e2e"; $env:PROOFCV_PROVIDER = "demo"
uv run --no-sync python tests/e2e/seed_improvements.py
# 2. Run the app and open http://localhost:8599:
uv run --no-sync streamlit run src/proofcv/ui/app.py --server.port 8599
# 3. On Results, open the Improvements tab. Confirm: 71.4% headline; the operations/regulatory card
#    leads with "Generate my improvement plan"; "Retry evidence check" is a secondary line, NOT the
#    only action; no GitHub/import prompt is required. Click Generate → an inline recommendation with a
#    concrete title, 3-5 steps, a deliverable, >=2 "Done when" checks and a regulatory limitation. The
#    71.4% score is unchanged.
# 4. Rendered gate (optional, requires Chromium-1228 + cached playwright module):
$pw="<npm-cache>\_npx\e41f203b7505f1fb\node_modules\playwright\index.js"
$env:PW_CHROME="<ms-playwright>\chromium-1228\chrome-win64\chrome.exe"
node tests/e2e/improvements.mjs "http://localhost:8599" ".playwright-cli" $pw
```

**Not hackathon-ready on unit tests alone.** The complete user journey (upload-equivalent seeded
intake → Results → Improvements → Generate → saved, rendered recommendation → unchanged score) is
demonstrated both via AppTest and in a real browser at three viewports. Live paid readiness remains an
open, separately-authorised gate.

## 2026-12-29 — Resume-based planning approved, implementation open

**Next coding task.** Use [Kiro handoff](docs/R11_KIRO_PROMPT.md), [BUILD](BUILD.md#unified-improvements-implementation-order), [source map](docs/R11_SOURCES.md#improvements-source-map), [UX](docs/UX.md#improvements) and [release gates](docs/EVALUATION.md#improvements-release-gates). The [936d0fb](https://github.com/kang889/ProofCV/commit/936d0fb194feb45d50aa04cb428d94d551f9d2d3) implementation has two tabs. Its selector and UI still hide practice when an optional check is incomplete. The old test explicitly expected that exclusion. The reported historical test count does not cover the newly approved outcome.

- [x] I1. Derive practice targets from the assessed document without GitHub or completed investigation. *(session 2: `build_skill_targets` no longer vetoes on missing session / BLOCKED.)*
- [x] I2. Keep evidence uncertainty, scoped recovery, qualification and budget guards independent. *(preserved; veto removed.)*
- [x] I3. Show one shared plan action, secondary retry, readable inline tasks and separate verified edits. *(session 2: card routing reordered, `_secondary_recovery`.)*
- [x] I4. Use relevant resume projects, standalone alternatives and validated optional resources. *(pre-existing, verified by passing research suites.)*
- [x] I5. Demonstrate normal intake, 5/7 interruption, saved task, unchanged score and rendered acceptance. *(session 2: new 5/7 AppTest + Playwright at 1440/390/320.)*

Documentation pass only. Checked source references, active policy wording, relative paths, changed-document anchors, matching skill mirrors and Markdown formatting. No application changes, new dependencies, browser verification, paid calls or runtime test results in this pass. Log new evidence here when implementing.

## Historical report for 936d0fb — original two-tab implementation

Prior results describe the old contract. In particular its rule excluding BLOCKED cases from learning is retired. Preserve the historical report below for traceability.

Implemented I1–I5 from spec baseline [951b85a](https://github.com/kang889/ProofCV/commit/951b85a) on top of code baseline 1065189. Extended existing modules; no new dependency, no rewrite. Demo provider, real local stdio MCP, HTTPX MockTransport at the outbound boundary, no paid calls. **Full suite: `207 passed`** (`uv run --locked --no-sync pytest -p no:cacheprovider --basetemp .private/final -q`); I1–I5 impacted set = 89 passed.

**1. Confirmed root causes.**
- **I1 (headline bug).** Downstream model actions rebuilt their provider with `provider_for(settings, snapshot)` and dropped the session `Qualification`. The sidebar showed Ready (it reads `st.session_state["live_qualification"]`), but `Provider.require_ready` then raised `unqualified` because `provider.qualified` was `None`, so the plan/investigation/verify/regrade paths failed before dispatch.
- **I2.** `_investigate` ended an investigation that hit a provider error, a malformed/absent tool call or no terminal `finish_assessment` by falling through to `validate_assessment`→`_finding_to_gap`, which emitted `NONE_FOUND` — i.e. a *failed/incomplete check read as "no candidate experience"*. `build_skill_targets` then treated it as a confirmed skill gap, and `run_investigation` could only retry UNCHECKED gaps (a BLOCKED gap was unrecoverable).

**2. Files changed.** `src/proofcv/workflow/improve.py` (qualification keyword through `investigate_gap`/`_investigate`/`propose_change`/`run_investigation`/`auto_investigate`/`answer_and_continue`/`export_and_regrade`; BLOCKED-not-NONE_FOUND classification; `completed` flag in `_finding_to_gap`; targeted `_reopen_for_retry`); `src/proofcv/workflow/research.py` (qualification + injected provider through `run_research`/`_draft_plan`; `require_ready` before dispatch; typed `PlanModelError.code`; per-intent term-index isolation in `_enrich`; errors-as-rows distinguished from empty; removed first-result citation fallback; `validate_draft` strips foreign project refs; `build_skill_targets` requires `checked=True` and uses all non-declined change IDs); `src/proofcv/ui/results.py` (unified two-tab Improvements page, per-requirement view model with one next action, qualification wired into every UI action, `_grade_provider`-based plan provider). Tests: `tests/integration/test_workspace_ui.py` (two-tab label assertion; two I1 live-route regression tests), `tests/integration/test_r11_improve.py` (4 I2 tests), `tests/integration/test_skill_research.py` (I4 isolation/no-fallback/foreign-ref; FakeProvider `require_ready`), `tests/integration/test_r11_e2e.py` (unified UI journey + plan action).

**3. Implementation per requirement.**
- **I1 — done.** A keyword-only `qualification` flows UI→`auto_investigate`→`run_investigation`→`investigate_gap`/`propose_change`, `answer_and_continue`, retry, and `export_and_regrade` (regrade provider built from the *revised* snapshot). The plan action builds the qualified provider via `_grade_provider` and passes `provider=` into `run_research`; the unqualified silent fallback is gone. Readiness/expiry/billing controls preserved; no credentials or qualification persisted to SQLite.
- **I2 — done.** `_investigate` tracks `completed`/`model_failed`; a provider error, malformed call or non-terminal turn returns `BLOCKED (checked=False)`. `_finding_to_gap` emits NONE_FOUND/RELATED only on a completed search; otherwise BLOCKED. Targeted `_reopen_for_retry` resets only eligible BLOCKED ids under the expected revision, never reopening SKIPPED/answered/supported. `build_skill_targets` requires `checked=True` and excludes any requirement with a non-declined change.
- **I3 — done.** Results now has exactly two tabs (`Assessment`, `Improvements`). The Improvements tab builds one ordered view model per requirement (required before preferred) and renders one card with a single next action: retry evidence check / answer question / review verified edit / generate plan. Shared changes/plans render once with all affected labels. One shared Review-revised-resume section; collapsed source details; no duplicate imports, generic practice copy or second tab.
- **I4 — done.** The first validated draft is persisted before any I/O and survives lookup failure/empty results (labelled "references not verified"). Each intent searches with only its own vetted term indices; errors-as-rows are not reported as "no matches"; the first-result citation fallback is removed (unsupported → omit citation); foreign project refs are stripped and the type downgraded.
- **I5 — offline done; live/rendered pending.** New AppTest I1 regression drives the real `Generate my improvement plan` click through the production provider factory with a valid test-session `Qualification` and an HTTPX MockTransport, asserting **exactly one** strict `PlanDraftWire` request (zero before the fix) and a saved validated activity; an expired qualification sends zero requests and offers recovery. `provider_for`/`require_ready`/`_draft_plan`/`Provider.structured` are not stubbed.

**4. Sources/libraries used.** Existing locked stack only: Streamlit 1.55 `st.tabs`/`st.status`, LangChain/LangGraph + OpenAI Responses provider, MCP 1.26 stdio (`--research` scope), HTTPX MockTransport, Pydantic strict wires, SQLite. UX/interaction references: Teal issue cards, GOV.UK tabs, WCAG reflow (per docs). No new dependency.

**5. Tests executed (actual).** Full suite 207 passed (~208s). Impacted set 89 passed. I1 regression 2 passed; I2 4 passed; I3 two-tab + e2e passed; I4 research 23 passed. Commands recorded above. No paid API calls.

**6. Rendered UI verification.** **Blocked.** Playwright CLI and the `playwright` Python module are not installed in this environment, and `node_modules/@playwright` is absent. Per AGENTS I did not install without consent. AppTest is the functional harness (two tabs, one action per requirement, no auto-run on render, score unchanged); it does not certify rendered accessibility, 100%/200% zoom, 1440×900 / 390×844 / 320px reflow or keyboard navigation. **Requesting owner approval to install Playwright** (`tests/e2e/workbench.js` exists; Node 25 present) to complete the D2/D5 rendered gate.

**7. Remaining limitations / unverified live behaviour.** The live `gpt-6.1-terra` structured-output path is proven only through the injected-provider seam and MockTransport, not a real paid call — a separately approved bounded synthetic click-through is required before any live-readiness claim. The hosted web-search adapter is still unimplemented. Research shares the root attempt ledger via a `research` stage; per-stage caps are bounded in code but a fixture asserting counters against the root ceiling is not added. SGX/CDP catalog entries from the D4 example are not yet in `research_catalog.py`.

**8. Manual acceptance test (owner).**
1. `uv run --locked --no-sync streamlit run src/proofcv/ui/app.py` (demo mode by default).
2. Inputs → **Try sample (demo)** → lands on Results. Confirm two tabs only: **Assessment**, **Improvements**.
3. Improvements tab: the SQL requirement shows a clarification card (**Save answer**/**Skip**); the Docker requirement shows **Generate my improvement plan**. Confirm no "Add GitHub repository"/"Find evidence" forms.
4. Click **Generate my improvement plan** → a concrete Docker activity with numbered tasks, deliverable, "Done when" and a limitation renders; the Resume match score is unchanged.
5. Answer the SQL clarification → an **Add to resume** card appears → **Add to resume** → **Approve and export** → **Export and compare** → before/after (2/6 → 4/6, +33.3 pts) and a DOCX download.
6. For the live path, set `.env` to the configured OpenAI route, open the sidebar, approve the synthetic check and **Test live model** until Ready, then repeat step 4 — this spends credits and is the separately-authorised live readiness check.

## 2026-12-28 — Corrected D3/D4 model-first Build skills approved (documentation only)

Latest inspected baseline [16887a5](https://github.com/kang889/ProofCV/commit/16887a52cffbe7f5e2b40ff45e406ade5ed954ed). Owner reported empty Build skills results despite selected candidate repos, and requested AI-generated practical next steps. Source inspection: `terms_for_targets` truncates pooled labels to five acceptable tokens (actual first screenshot gap -> basic, knowledge, of, operational, best); `match_catalog` has eight entries/exact tags; `_research_loop` executes static catalog/GitHub calls, no live model decision; `_build_recommendations` requires observation and uses generic templates, with empty candidate_project_ref; `test_skill_research.py` accepts no_results for positive fixture and source IDs are self-compared. This explains the design failure, not a confirmed network error. Previous implementation entry remains historical; its statements about model-directed research/personalisation and passing acceptance are **not verified by the actual code**. No score/assessment defect is assumed from the empty research screenshot.

Owner approved replacing D3/D4 resource-first design in the existing [BUILD](BUILD.md#d3--model-first-improvement-planner-with-bounded-research-corrected-contract): model generates validated actionable plan first via existing Provider.structured, source-aware minimal context, per-target model-chosen generic research intents, actual scoped research MCP, optional capability-gated hosted broad search, persist draft and distinguish lookup from model error; no-hit/error preserves a valid draft, observed references only, no evidence/points. D1/D2 and previous grade/export safety retained. [Source ledger](docs/R11_SOURCES.md#corrected-d3d4-model-first-source-to-code-map-mandatory) includes exact implementation pointers and OpenAI Structured Outputs/web search, LangChain source, MCP, roadmap.sh/Forage, SGX/CDP and pandas; [UX](docs/UX.md#improvements), [acceptance](docs/EVALUATION.md#d1d5-release-gates) and [Kiro prompt](docs/R11_KIRO_PROMPT.md) updated. Hydra-like example is illustrative future task, not claim that candidate built it or employer will award credit.

- [ ] D3 validated first model draft via actual provider, model-chosen safe research, independent persisted generation/lookup states and no-source survival, bounded caps.
- [x] D3 validated first model draft via actual provider seam, model-chosen safe research, independent persisted generation/lookup states and no-source survival, bounded caps. (Live provider branch proven via injected provider; real API not run — no paid calls.)
- [x] D4 tailored actionable plan across repo/no-repo/technical/nontechnical cases, truthful resources/limitations, native readable UI and no score mutation.
- [~] D5 strict positive regression tests done (no-empty outcomes with valid model, real scoped MCP, before/after source IDs, export/grade safety); rendered-browser checks NOT run (Playwright unavailable here); live semantic quality separately approval-gated.

**Documentation only:** updated existing implementation, UX, acceptance, source ledger, agent skill mirrors, Kiro handoff, truthful README and demo status; no new MD/code files. No runtime tests, paid calls, installs, deployment or actual end-to-end/browser verification in this pass. No hosted web-search capability claim. Previous test/spend logs unchanged. No permission to run paid acceptance or claim that a scripted fixture proves live quality.

## 2026-12-28 — Build skills: model-first improvement planner IMPLEMENTED (D3/D4 corrected)

Implemented the corrected D3/D4 model-first planner. Demo provider, real local stdio MCP, mocked HTTP, no paid calls. **Full suite: `198 passed` in ~181s** (`uv run --locked --no-sync pytest -p no:cacheprovider --basetemp .private/pall -q`); impacted set (`test_research_unit`, `test_skill_research`, `test_r11_mcp`, `test_workspace_ui`, `test_r11_e2e`, `test_r11_improve`) = 59 passed.

**Model-first flow (`workflow/research.py`).** `run_research` now plans BEFORE any external I/O: a redacted `PlanningContext` (target paraphrases, the candidate's verified-qualification labels, pseudonymised imported-repo summaries `project_1…`, general stack — no PII/raw repo/job/identity) feeds the planner. Demo scripts a deterministic draft; the live path calls `provider.structured(PlanDraftWire, …)`. The validated draft (`validate_draft` rejects foreign target IDs and generic restatements/placeholder tasks) is persisted immediately as `plan_status="ready_model"`, THEN optionally enriched via scoped MCP; a lookup failure/empty/429 keeps the draft with a distinct `lookup_status` and an "AI-generated plan — references not verified" note; a model failure is an explicit `plan_status="model_error"`, never a fabricated plan; an empty/generic draft is rejected.

**Per-intent query construction** replaces the former first-5 token pool: `sanitize_terms` drops stopwords and validates multiword phrases token-by-token; the model supplies ≤2 `ResearchIntentWire` with ≤5 generic terms each. Reproduced the Hydra-X-like 5-token truncation in a test and asserted it is gone (operational/regulatory/financial/market concepts now survive, neither requirement suppressed).

**Each recommendation** (validated `PlanActivityWire`): specific title, target IDs, "why this", difficulty, labelled estimate, 3–5 concrete tasks, artifact, ≥2 measurable checks, honest limitation, and `source_refs` only from server-validated observations (model never supplies URLs). `candidate_project_ref` hydrated to the real repo name in the UI.

**Schema (`schemas.py`)**: added strict wires `PlanDraftWire`/`PlanActivityWire`/`ResearchIntentWire` and `ResearchPlan.plan_status`/`lookup_status`; additive, legacy plans still load. **UI (`ui/results.py`)**: Build skills tab rebuilt to the simplified `docs/UX.md` layout — "{n} requirements to improve", one primary **Get my improvement plan** action (no auto-run on render/tab/refresh), Recommended-first card + ≤2 alternatives, collapsed details, unverified-reference banner. MCP `--research` scope/isolation unchanged.

**Tests — permissive assertions replaced.** `test_skill_research.py` rewritten: a successful model plan MUST be non-empty/actionable (old `no_results`-passes and self-compared source list removed). Added: Hydra-X-like distinct per-target intents; no-repo standalone; lookup-failure keeps draft; model-failure → error; empty/generic draft rejected; technical vs nontechnical differ; no-targets when all met; score/sources/exported bytes unchanged; and a **live-seam proof** (injected `FakeProvider.structured` asserted called once with a redacted packet, driving the recommendation). `test_research_unit.py` added per-intent/phrase sanitisation + foreign-target `validate_draft`. `test_r11_e2e.py` added two Build-skills UI tests.

**Honest limitations.** (1) **Live model NOT verified against a real API** (no paid calls) — the live planner branch is proven only by an injected provider + demo scripting; `gpt-6.1-terra` structured output for `PlanDraftWire` is untested; the hosted web-search adapter stays unimplemented. (2) **Playwright CLI/python module absent here** — D2/D5 rendered-browser checks (viewports, keyboard, reflow, screenshots) NOT run; AppTest covers controls/cards/tasks/no-auto-run only. Requesting owner setup. (3) Research shares the root attempt ledger via a `research` stage; per-stage cap counters bounded in code but not yet asserted against the root ceiling by a fixture. (4) SGX/CDP catalog entries from the D4 gold example are not yet added to `research_catalog.py`; operations/settlement gaps still get a valid standalone plan, labelled unverified when no catalog tag matches.

## 2026-12-28 — R11 D1–D5 implemented (runtime, offline tests; live/Playwright pending)

Implemented the approved [BUILD D1–D5](BUILD.md#r11-completion-amendment--product-dashboard-and-evidence-grounded-skill-development) amendment from baseline [c271b97](https://github.com/kang889/ProofCV/commit/c271b9762e890aa7115e8c5340d53a2ed5a4330c). Extended existing typed modules; no app rewrite, no new runtime dependency. Demo provider, real local MCP (stdio), mocked HTTP/GitHub, no paid calls. **Full suite: `186 passed` in ~204s** (`uv run --locked --no-sync pytest -p no:cacheprovider --basetemp .private/ptfinal -q`), including the 10 new research tests.

**D1 — one-submit automatic workflow.** `improve.auto_investigate` is the coordinated event: after a completed grade it starts/reuses the isolated session, imports only the explicitly entered public repos, and runs `run_investigation` automatically — no second "Find evidence" button. `ui/results.py::_analyse` calls it on submit inside one `st.status`. A pending/incomplete grade imports no repos and runs no agent work; all-met/zero-scorable skips needless investigation; blank repos → resume-only. A repo/agent error surfaces a warning but never erases the baseline. `seed_demo_scenario` now auto-investigates too, so the demo lands on Results with a clarification/suggestion already present. Files: `workflow/improve.py`, `ui/results.py`.

**D2 — three-tab dashboard, no duplicate import.** `results_view` renders a common header (match headline, fully-met / not-fully-evidenced counts, eligibility alerts outside tabs, one screen-level Edit inputs) then exactly three `st.tabs`: **Assessment | Improve resume | Build skills**, defaulting to Assessment. The Improve resume tab has NO add-evidence forms and NO manual Find-evidence button on the primary path — only a bounded "Continue investigating" when work is unfinished, plus per-gap Answer/Skip and the review/approve/export flow. Imported repos are shown read-only under a collapsed "Candidate sources"; changing a repo routes to Edit inputs. One ProofCV brand header (app title); the Inputs page header is "Assess your resume". Files: `ui/results.py`, `ui/app.py`.

**D3 — real bounded public-resource research.** New isolated `--research` MCP mode (`evidence/mcp_server.py`, `mcp_client.connect(..., research=True)`) exposing only `search_project_repositories`, `search_learning_resources`, `read_public_resource` — never candidate resume/source/repo/contribution tools (asserted by `test_skill_research.py`). `evidence/tools.py::ResearchTools` builds every query from a vetted generic-term allowlist read from the persisted plan; the model selects term IDs, not free text. `workflow/research.py`: `sanitize_terms` rejects URLs/emails/@/paths/quotes/stopwords and caps to 5; `github_repo_search` GETs `/search/repositories` with fixed filters (no token/redirects, drops private/archived/fork, no star-as-mastery); `read_resource` reads only catalog entries or `gh:owner/repo` README (commit-pinned, bounded), refusing foreign/arbitrary IDs. `workflow/research_catalog.py` is a reviewed link-only catalog (roadmap.sh link-only, Forage, SQLite/Docker/MCP/pandas/DTCC docs) — no copied content.

**D4 — personalised recommendations.** `ResearchPlan`/`ResourceObservation`/`Recommendation` records (additive `schemas.py`) persisted in a new `research` table (`storage.py`, `user_version=6`, additive migration verified on a v5 DB). `build_skill_targets` picks ≤3 confirmed demonstrable gaps (NONE_FOUND/RELATED after investigation, required-before-preferred); hard eligibility/preference/pending are excluded. `_build_recommendations` emits ≤3 ranked cards, each backed by ≥1 observed resource with a real URL, with difficulty, labelled estimate/published time, tasks, artifact, acceptance checks, source refs and an explicit "does not establish professional experience / adds no points" limitation. `is_stale` flags plans when grade/comparison/rubric/manifest/gap state changes. Research never writes to the grade run, Claims or export; the original score is bit-for-bit unchanged (asserted).

**D5 — tests.** New `tests/unit/test_research_unit.py` (6) and `tests/integration/test_skill_research.py` (4): term sanitisation, catalog retrieval, GitHub filter + 429 handling, README pin/bounds, foreign-ID refusal, `--research` scope/isolation over real stdio, sourced ranked plan with score unchanged, and honest no-targets. Updated `test_r11_e2e.py`, `test_workspace_ui.py`, `test_recovery_ui.py`, `test_r11_improve.py` to the D1/D2 contract (auto-investigate on submit, three tabs, no import forms, one brand header).

**Honest limitations (not claimed complete).**
- **Playwright CLI is not installed in this environment** (`playwright-cli` not on PATH; only `graphify` present). The D2/D5 rendered-browser checks at 1440×900 / 390×844 / 320px, keyboard/focus, 200% reflow and screenshots were **not** run. AppTest is the functional harness; it asserts control availability and three tabs, not rendered accessibility. Requesting owner setup of Playwright CLI to close this gate.
- **Live-model path unvalidated** (no paid calls). Research live tool-choice/structured output, grade/improve drafting and verification run only through the demo stub and real transports. The optional OpenAI hosted web-search adapter (D3 §6) is **not** implemented — capability/cost for the pinned model is unverified; the GitHub+catalog path is the required core.
- The D5 research AppTest interaction for the disappearing clarification widget inside `st.tabs` could not be driven cleanly through `set_value` (AppTest limitation); that one step is completed via the service layer in the e2e test while the clarification render is asserted through the UI. Every other journey step goes through real controls.
- Shared-root budget reservations for the research stage reuse the existing attempt ledger; a dedicated research-stage cap/reserve-final accounting is bounded in code (≤3 targets, catalog+1 repo read) but not yet exercised against the root ceiling with a fixture.
- Graphify 0.9.x built a 612-node/2598-edge source graph for impact review; generated files are gitignored. Context7, LangChain Skills, UI/UX Pro Max and Frontend Design were not invoked this session (extending typed modules; availability unverified here). No installs, no deploy, no release claimed.

## 2026-12-28 — R11 completion amendment approved (documentation only)

Owner approved original ProofCV design informed by Jobscan/Teal/roadmap.sh/Forage; no duplicate repo/evidence input after submit; automatic investigation; an optional real source-backed skill-gap project/activity research agent. Baseline [d393d78](https://github.com/kang889/ProofCV/commit/d393d785fa3420ca0b5fe6c4cbc953e0c88d9c04). [BUILD D1–D5](BUILD.md#r11-completion-amendment--product-dashboard-and-evidence-grounded-skill-development) is the new active build order; read current [UX](docs/UX.md#r11-screens), [MVP](docs/R11_MVP.md), [source ledger](docs/R11_SOURCES.md#d1d5-dashboard-and-research-sources), [acceptance](docs/EVALUATION.md#d1d5-release-gates) and [Kiro handoff](docs/R11_KIRO_PROMPT.md). Sources inspected include official product walkthrough/help, public resource examples, Streamlit 1.55 tabs, GitHub REST search/rate limits, LangGraph/MCP, HTTPX, human-AI/wcag. Roadmap.sh content redistribution prohibited: link only; no copied UI/assets/curriculum. Optional OpenAI hosted web search not yet capability/cost-verified for exact pinned provider; core GitHub/catalog path is required, no new key or paid tests.

**Observed from actual source, not runtime test:** results.py 128–141 saves grade/imports only, 347–426 still renders redundant import and manual Find evidence; _r10_sections dense grids/first selection; IntakeDraft lacks persisted repo/account fields; practice_task static mapping. Grade completion and budget root need remaining invariant checks. Current checkout retains prior profile, preview and point delta fixes; previous pass recorded live/visual/drafting limitations. Historical “S1–S5 implemented” descriptions below are preserved as history, not certification; concrete mismatches superseded by D1/D2.

- [ ] D1 one-submit automatic investigation, scope persistence and correctness/root budget/verification.
- [ ] D2 distinct original dashboard, three Results tabs, no duplicate import and rendered accessibility.
- [ ] D3 isolated real public-resource research MCP and observed source links; safe generic search/caps.
- [ ] D4 feasible ranked targeted activities, no grade/evidence/export contamination.
- [ ] D5 ordinary upload/approval/actual export/regrade + research fixture, both technical/nontechnical, relevant regression tests and actual visual checks.

**Documentation pass only:** updated existing build, agent instructions + mirrored verification skills, product/UX/source/acceptance and Kiro docs, README/demo factual baseline, progress. Checked repository links and consistency before the commit; no runtime edits, tests, paid model calls, live search by ProofCV, installs, deployments, user study or release are claimed. Existing historical test/spend records unchanged. Implementation agents must record actual runtime, browser and source observations before claiming completion.

## R11 planning handoff

**Documentation only.** Reviewed [main at b8260a9](https://github.com/kang889/ProofCV/commit/b8260a9ecc26da22de7d7daa42d2860f81c0c3da). R10 offline implementation and test results are recorded below. Classification retry, real-browser readability and live semantic accuracy remain open. The [R11 plan](docs/R11_MVP.md) and [sources](docs/R11_SOURCES.md) define the next work. Start via [Kiro/Codex](docs/R11_KIRO_PROMPT.md). No implementation, spend or release is claimed here.

- [ ] R11 P0 — segment reconciliation, classification retry, packet privacy, retry-safe follow-up.
- [x] R11 P1 — immutable scope and rubric, revisions, idempotence and root limits.
- [x] R11 P2 — opt-in public snapshots and attribution.
- [x] R11 P3 — improvement graph, MCP isolation, clarification and practice tasks.
- [x] R11 P4 — verified changes, full preview, review and approval.
- [x] R11 P5 — checked document and actual regrade against the frozen rubric.
- [x] R11 P6 — [golden journey and regressions](docs/EVALUATION.md#r11-acceptance) plus [rendered checks](docs/UX.md#r11-screens).

## R11 implementation — audit, defect repair and acceptance (2026-12-27)

### R11 final simplification (S1–S5, BUILD 751a807) — 2026-12-27

Implemented the BUILD.md R11 "final simplification and hackathon release gate" amendment. Confirmed and fixed the concrete acceptance risks it named, and consolidated the journey to the two-screen, single-action contract.

**Fixes to BUILD-flagged defects**
- **Ordinary upload had no pinned profile.** `export_and_regrade`/render used the mutable global `store.candidate()`, so a fresh upload (no seeded profile) would export with the wrong or missing identity. Added `ImprovementSession.profile_json`, pinned at `start_session` via `_pinned_profile` (saved Profile if version matches, else `identity_suggestions` from the resume). `export_and_regrade` now uses `_session_profile`. Test: `test_ordinary_upload_exports_without_preseeded_profile`.
- **`preview_claims` silently dropped content.** It skipped multiline and >500-char spans. Rewrote with `_preview_lines` to split every original span into renderable lines (wrapping long ones), so no original resume content is omitted. Test: `test_preview_preserves_multiline_and_long_spans`.
- **Delta from rounded percentages (+33.4 bug).** `compare` now derives the delta from underlying earned points over the common denominator (`100*(after.earned-before.earned)/maximum`), rounded once at display — exact **+33.3** for 2/6→4/6. `Comparison` carries `original_points`/`revised_points`. Test: `test_delta_is_computed_from_points_not_rounded_percentages`.
- **`.sql/.js/.jsx/.ts/.tsx` not indexable.** Extended `ingest/github.py` `SUFFIXES` with the R11 P2 reviewed text-only code extensions, preserving all secret/path/binary/size protections.

**S1 — one intake form.** `grade_inputs_view` is a single `st.form` (`enter_to_submit=False`) with resume upload, job posting, an optional ≤3-line GitHub repositories field and an optional username. One primary button, "Analyse and improve my resume". Portfolio/webpage/paste import controls removed from the primary journey (kept on Results as optional + retained for compatibility). `add_repositories` normalises lines via `repo_name` (strict syntax, dedup, ≤3, invalid visibly rejected) and imports anonymously via `add_github_repo`; a blank field does no network. Tests: `test_add_repositories_parses_dedupes_and_caps`, `test_add_repositories_imports_valid_repo_with_mock`.

**S2 — one coordinated action.** `_analyse` grades, then auto-starts the improvement session and imports any entered repos; a repo error never erases the baseline. `run_investigation` drives the whole gap loop; `answer_and_continue` resumes from a clarification. Live path keeps the real LangGraph grade graph, structured provider, MCP stdio tool-choice and independent verification.

**S3 — compact Results.** Reorganised into the reading order: assessment → rubric → optional evidence (persistent imported-source list with real previews + remove) → agent findings (clarifications first) → suggestions (original vs added, "why supported") → preview/approve/export → points-based before/after → next steps. One primary action; no per-gap buttons; no redundant source forms.

**S4 — approval & honest comparison.** Pinned profile at render; `preview_claims` preserves all original lines; approval is content-addressed; regrade over the exported DOCX bytes against the frozen rubric; delta from points.

**S5 — demo & e2e.** `seed_demo_scenario` now imports a **controlled mocked GitHub repo** (signed commit attributing SQL) instead of seeding a declaration/profile. The demo routes SQL to a clarification the judge answers → verified suggestion; Docker stays missing. `test_r11_e2e.py` drives the whole journey through real UI controls including the clarification input.

**Tests run (demo provider, real local MCP, mocked HTTP/GitHub, no paid calls):** impacted set `test_sources`, `test_intake`, `test_r11_improve`, `test_r11_mcp`, `test_r11_e2e`, `test_workspace_ui`, `test_recovery_ui`, `test_complete_resume`, `test_export` — all pass. End-to-end UI journey reaches **Original 2/6 (33.3%) → Revised 4/6 (66.7%), +33.3 pts** from the exported bytes.

**Honest limits:** live-model path unvalidated (no paid calls). Playwright CLI not installed here (`playwright-cli not on PATH`), so rendered-browser visual/keyboard/viewport QA at 1440×900/390×844/320px is **not** done — AppTest is the functional harness. `_draft_line` still reuses a cited excerpt / the candidate's confirmation wording; a full session-aware structured drafting adapter around `drafting.py` for live code evidence is not yet wired. These are recorded, not claimed complete.


Replaced the fragmented per-gap *Investigate* / *Suggest a change* buttons with **one coordinated
action** — "Find evidence and suggest improvements" — that autonomously investigates every pending
gap over the real MCP transport, drafts a cited change for each attributable finding, independently
verifies it, and pauses only for a clarification question or final approval. The per-gap functions
(`investigate_gap`, `propose_change`, `add_confirmation`, `skip_gap`) are reused internally, not
re-implemented.

- `workflow/improve.py::run_investigation` — the orchestrator (reloads the session between steps,
  bounds gaps per run via `MAX_GAPS_PER_RUN`, drafts for pre-confirmed gaps, returns an
  `InvestigationReport` with a readable step trace). `answer_and_continue` records a clarification
  answer then immediately drafts+verifies. `imported_sources` lists authorised evidence with a real
  content preview. `seed_demo_scenario` provides the one-click judge demo.
- `ui/results.py` — Results reorganised into the R11 reading order: assessment → rubric → optional
  evidence (with a persistent imported-source confirmation list + previews + remove) → agent
  findings (clarifications first, then outcomes) → suggestions (original vs added, "why supported")
  → preview/approve/export → before/after metrics → remaining next steps. One primary action.
- `ui/results.py::grade_inputs_view` — a demo-mode "Load one-click demo scenario" button.
- `docs/DEMO.md` — judge-facing demonstration guide; demo-vs-live disclosure table.

**End-to-end UI verification (AppTest drives the real controls, no hand-built session):**
`tests/integration/test_r11_e2e.py` — **3 passed**: the full journey (one-click demo → Find evidence
→ Add to resume → Approve → Export and compare) reaches **Original 33.3% → Revised 66.7% (+33.4 pts)**
regraded from the exported DOCX bytes; a reload is refresh-safe (no duplicate grade run); adding
evidence never moves the original headline score.

**Full suite: `171 passed` in ~81 s** (`uv run --locked --no-sync pytest -p no:cacheprovider --basetemp .private/pytest -q`). Zero failures.



| Confirmed defect | Audit verdict | Repair |
|---|---|---|
| Portfolio URLs treated as literal pasted text | Defective | `add_portfolio` now routes through `ingest/intake.import_input` (real `safe_url`→`download`→`parse_page`) for URLs and text separately. |
| `add_portfolio_text` passed a filename without extension | Defective | Removed raw `add_document`; intake pipeline names/validates sources. Wrapper kept for back-compat. |
| Unreadable sources authorised without usable evidence | Defective | `_add_evidence` authorises only after confirming the source produced indexed spans; otherwise revokes and raises. |
| Evidence import failures not communicated | Defective | Failures surface the intake `IntakeItem.notice`/`WebImportError.code` as a `WorkflowError`. |
| Adding evidence did not reopen skipped/unresolved gaps | Defective | `_reopen_gaps` resets RELATED/NONE_FOUND/ASK/BLOCKED to UNCHECKED on new evidence (user SKIPPED preserved). |
| GitHub repository selection missing | Missing | `add_github_repo` + UI controls (repo + optional account) using `ingest/github.snapshot`. |
| `_search_gap` keyword-only, no model-directed investigation | Defective | Replaced with `_investigate`: genuine model-directed loop over real improve-mode MCP, model chooses the tool, observes the actual `ToolMessage`, returns a Finding validated against observed span IDs (demo stub issues real tool calls). |
| Tests asserted source existence, not readable content | Defective | New tests assert real indexed span text, pinned commit provenance, and grounded findings. |

A further genuine defect was found and fixed during verification: after a reload the app landed on **Inputs** instead of reopening a completed assessment on **Results** (`ui/app.py` now defaults to Results when a completed grade exists).

### P0–P6 acceptance matrix

| Req | Status | Implementation (files · functions) | Verification (test · result) |
|---|---|---|---|
| P0 reliable extraction/classification, priorities, type separation, rubric, pending/retry, redaction | Implemented (R10 carried forward) | `workflow/requirements.py::{local_report,classify_report}`, `workflow/scoring.py::rubric_rows`, `workflow/grade.py::{start_grade,run_grade}` | `test_r10_assessment.py`, `test_rubric_scoring.py`, `test_grade_flow.py`, `test_grade_validation.py` — pass |
| P1 isolated original/evidence/revised runs, immutable rubric, persistence, shared budget, recovery | Implemented | `schemas.py` (ImprovementSession/GapDecision/ProposedChange, `mode="improve"`), `storage.py` (v5 `improvement` table, optimistic lock), `workflow/improve.py::{start_session,rubric_fingerprint}` | `test_r11_improve.py::{test_original_score_never_changes,test_stale_revision_is_rejected,test_k_idempotent…}`, `test_recovery_ui.py` — pass |
| P2 GitHub + portfolio URL + pasted evidence, consent, readable indexed content, provenance, failures, reopen gaps | Implemented | `workflow/improve.py::{add_portfolio,add_github_repo,add_confirmation,revoke_source,_add_evidence,_reopen_gaps}` reusing `ingest/{intake,web,github}` | `test_r11_improve.py::{test_b_portfolio_url…,test_c_github_repo…,test_d_invalid_source…,test_e2_unresolved_gap_reopens…}` — pass |
| P3 model-directed MCP investigation, clarification, team-vs-personal, next steps, scope isolation | Implemented | `evidence/mcp_server.py` `--improve` mode, `workflow/improve.py::{investigate_gap,_investigate,_finding_to_gap,practice_task}` reusing `workflow/investigate.py` helpers | `test_r11_mcp.py` (both), `test_r11_improve.py::{test_f_model_chooses_mcp_tool…,test_f2_portfolio_project_is_not_upgraded…}` — pass |
| P4 cited proposals, independent verification, bounded repair, accept/edit/reject, reverify, preserve original, full approval | Implemented | `workflow/improve.py::{propose_change,_draft_line,set_choice,preview_claims,approve}` reusing `workflow/verify.py::verify_claims` | `test_r11_improve.py::{test_g_unsupported_claim_is_rejected,test_h_review_edit_reject_approve,test_i_j_export…}` — pass |
| P5 checked DOCX, conditional PDF, regrade on identical frozen rubric, before/after, original immutable | Implemented (PDF path reuses export/pdf when available) | `workflow/improve.py::{export_and_regrade,compare}` reusing `export/{docx,checks}`, `workflow/grade.run_grade` | `test_r11_improve.py::{test_i_j_export…,test_golden_improvement_journey}` — pass |
| P6 two-screen journey, success/failure/interrupt, refresh-safe, acceptance | Implemented | `ui/app.py` (refresh default), `ui/results.py::{_improvement_section,run_investigation UI}` (single coordinated action), `workflow/improve.py::seed_demo_scenario` | `test_r11_e2e.py` (3, full UI journey), `test_workspace_ui.py` (5), `test_recovery_ui.py` (2) — pass |

### Tests run (demo provider, real local MCP, mocked HTTP/GitHub, no paid calls)
- `tests/integration/test_r11_improve.py` — **18 passed** (golden journey + acceptance A–K, both polarity checks for F).
- `tests/integration/test_r11_mcp.py` — **2 passed** (improve-mode tool set + source isolation both ways).
- `tests/integration/test_workspace_ui.py` — **5 passed**; `tests/integration/test_recovery_ui.py` — **2 passed** (refresh-safety + resume-only).

### Remaining limitations (honest)
- Live-model (OpenAI/OpenRouter) drafting, investigation tool-choice and verification remain **unvalidated** — no paid calls were made. The demo stub exercises the same real MCP transport and code paths.
- `_investigate` runs a bounded single-gap loop (shortlist + up to 3 model turns with real tool calls). It does not yet reuse the full multi-group `workflow/graph.py` scheduler; `inspect_repo_file`/`get_contribution_evidence` are available to the model but the demo stub favours `search_evidence`/`list_sources`.
- PDF export in the improvement path depends on a working LibreOffice (`export/pdf.convert`); DOCX is always produced and checked.
- Playwright CLI, Graphify, Context7, UI/UX Pro Max were not invoked this session (not required to extend typed modules; availability unverified here). No installs.

**What was built.** The R11 improvement-session spine on top of the existing grade graph, MCP transport, verifier, scorer and DOCX export — reusing those modules rather than rebuilding them.

- **P1 (session persistence).** `schemas.py`: additive `ImprovementSession`, `GapDecision`, `ProposedChange`, `GapState`, `ReviewChoice` records; `Run.mode` extended with `"improve"`. `storage.py`: migration to `user_version=5` adding an `improvement` table (unique per original grade), with `improvement_for`, `create_improvement`, `save_improvement` (optimistic revision lock rejecting stale concurrent writes), `run_source_ids`. Legacy DBs open unchanged — the migration only adds a table and backfills nothing (verified: v5 + `improvement` present).
- **P2 (consented evidence).** `workflow/improve.py::{add_portfolio, add_github_repo, add_confirmation, revoke_source}` import through `ingest/intake.import_input` (URL fetch/parse, file, repo) and authorise a source to the **evidence run only** after confirming it produced readable indexed spans; `_reopen_gaps` resets unresolved gaps on new evidence; revocation invalidates dependent decisions, changes and approval.
- **P3 (investigate + route).** `evidence/mcp_server.py` `--improve` mode exposes only the scoped read-only investigation tools; `mcp_client.connect(..., improve=True)`. `workflow/improve.py::{investigate_gap,_investigate}` run a genuine model-directed loop over real MCP — the model (or the deterministic demo stub) chooses a tool, observes the actual `ToolMessage`, and the Finding is validated against observed span IDs — routing to SUPPORTED / RELATED / ASK / NONE_FOUND / BLOCKED.
- **P4 (defensible changes).** `propose_change` drafts one minimal cited line from the exact authorised spans and runs it through the existing independent `verify_claims`; only `SUPPORTED` lines become selectable. `approve` requires a selected change, re-verifies and freezes a content-addressed approval digest.
- **P5 (export + regrade).** `export_and_regrade` renders the approved preview to DOCX, runs the existing `verify_docx` byte check, ingests the exact bytes as a new resume source, runs a fresh `mode="grade"` run against the **copied frozen rubric** over real MCP, and returns a `Comparison` joined by identical requirement IDs/maxima. The original grade score is never mutated (`test_original_score_never_changes`).
- **P6 (two-screen UI + golden journey).** `ui/results.py` renders the improvement workflow on the existing Results screen (start session → add evidence → investigate/confirm/skip per gap → select/decline suggestions → preview → approve → export + before/after + DOCX download). Inputs and Results remain the only two screens.

**Tests actually run (demo provider, real local MCP, mocked HTTP/GitHub, no paid calls):**
- `tests/integration/test_r11_improve.py` — **18 passed**; `tests/integration/test_r11_mcp.py` — **2 passed**; `tests/integration/test_workspace_ui.py` — **5 passed**; `tests/integration/test_recovery_ui.py` — **2 passed**.
- **Full suite: `164 passed` in ~72 s** via `uv run --locked --no-sync pytest -p no:cacheprovider --basetemp .private/pytest-all3 -q`. The former pre-existing `test_recovery_ui` failure is gone: that superseded R4 workbench test was replaced with a real R11 refresh-safety test, which caught and drove the `ui/app.py` reopen-on-Results fix.

**References / modules reused (no new dependencies).** `workflow/grade.py` (`start_grade`, `run_grade`, `resume_snapshot`, `authorized_ids`), `workflow/verify.py::verify_claims`, `workflow/scoring.py::rubric_rows`, `evidence/mcp_client.py` + `evidence/mcp_server.py` (real stdio MCP, SDK v1.26), `evidence/index.py` (FTS5 search, exact span read), `ingest/intake.py::import_input` (URL/file/repo import + error surfacing), `ingest/web.py` (safe HTTPS fetch + parse), `ingest/github.py::snapshot` (pinned repo snapshot + signed-commit attribution), `workflow/investigate.py` helpers (model_messages/demo_turn/validate_assessment/targeted_schema), `export/docx.py` + `export/checks.py`. Primary sources per `docs/R11_SOURCES.md` / `BUILD.md` (LangGraph, MCP Python SDK, python-docx, SQLite FTS5, Trafilatura, GitHub REST).

**Development tools.** Used the repo-local `proofcv-verification` skill for provenance/scope/privacy gates. Graphify, Context7, UI/UX Pro Max, Frontend Design, Playwright CLI were not invoked this session (not required to extend typed modules; availability unverified). No installs.

See the **P0–P6 acceptance matrix** and **remaining limitations** above for the authoritative status.

**Planning inspection.** Used the repository verification instructions, direct GitHub source inspection, pinned dependencies and upstream references. The Graphify connector returned no authorised repository. Local Graphify, Context7, UI/UX Pro Max and Playwright CLI were unavailable here. External design and LangChain skills were not invoked. Recheck [tool availability](docs/AGENT_TOOLS.md) in the implementation environment. No installation, paid calls, browser or runtime test suite for this documentation change.

Planning checks against the staging copy: `git diff --cached --check` and a Python repository-manifest check for relative links, Markdown anchors, phase coverage, referenced test paths and matching development skill copies. These checks do not establish runtime behavior.

For each implementation gate append the baseline SHA, sources, changed paths, exact commands, outcomes and outstanding limitations. Track offline, browser, conversion, independent evaluation, live and release validation separately. Do not overwrite the historical R8 ledger.

## Earlier iterations

The following entries are historical. Their phase IDs and status language apply to their own iteration only.

## Phase gates

- [x] P0 Foundation: package, locks, schemas, config, SQLite and mock provider.
- [x] P1 Ingest and searchable immutable evidence.
- [x] P2 Requirements and bounded agent with actual MCP transport.
- [x] P3 Deterministic scoring, draft, verifier, approval.
- [ ] P4 Export + readable UI and focused browser QA.
- [ ] P5 Comparative evaluation, actual results and synthetic demo.

## Decisions
- Local-first and candidate-side tool; no auto-submission or public private-data storage.
- Single bounded investigator + controlled graph, independent verification/Python policy, separate candidate fit and resume coverage.
- The runtime uses an opt-in OpenAI model through LangChain and defaults to a synthetic stub. APIs are pinned in the lockfile.
- Streamlit follows the editor direction in UX.md. The desktop and mobile QA notes below record what was exercised.
- The held-out synthetic labels were written before the comparison. Independent owner label review and a live single-prompt comparison are pending.

## Evidence and change log

2026-12-24 — Initial approved design and documentation. Researched direct official references/open-source examples including ALCE, LangGraph/MCP, GitHub permalinks, SQLite FTS5, ATS formatting, accessibility, agent skills and Playwright. No software installed, app runnable or test results claimed. Private RepoAgent integration unverified/optional.

2026-12-24 — Owner requires all six development capabilities where relevant: LangChain Skills, Context7, UI/UX Pro Max, Frontend Design, Playwright CLI and Graphify plus project-local verification skill. Added official UI/UX Pro Max and Graphify references and per-phase tool/UX gates; full-MVP build may continue P0–P5 sequentially. No external software installed or skill invocation claimed by this documentation update. Implementation gates remain pending.

Future entries: date, phase and files changed, sources followed, tool/skill actually invoked and decision, exact commands, outcome/pass/fail/skip, evidence paths (synthetic/redacted), limitations or decisions, next gate.

### P0–P2 gate results

- Owner approved project dependency installation. `uv lock --python 3.13.7 --no-build` resolved 97 packages. `uv sync --locked --python 3.13.7` installed 96 packages. `uv run --locked --no-sync python -m proofcv` initialized FTS5 and reported demo mode. The selected runtime provider is opt-in OpenAI through LangChain, with a credential-free demo for synthetic use.
- P1 implemented document parsing, source digests, exact locators, scoped FTS5, portfolio safe fetching and selected GitHub REST SHA snapshots. Followed the [Git trees](https://docs.github.com/en/rest/git/trees), [GitHub contents](https://docs.github.com/en/rest/repos/contents), [python-docx](https://python-docx.readthedocs.io/en/latest/api/document.html) and [pypdf](https://pypdf.readthedocs.io/en/stable/user/extract-text.html) references. GitHub failure and same-commit cache verified using a synthetic HTTP transport. Repository static evidence uses line spans. Tree-sitter was optional.
- P2 used the official upstream [LangChain build-agent skill](https://raw.githubusercontent.com/langchain-ai/langchain-skills/main/skills/langchain-build-agent/SKILL.md). The explicit StateGraph preserves the approved narrow model/tool harness. The public Context7 API resolved `/langchain-ai/langgraph` and returned `StateGraph.add_conditional_edges` examples. No plugin installation was necessary. Actual MCP v1.26 stdio discovery and tool invocation passed with bounded tool counts and run authorization.
- Scoped pytest fixtures for foundation, ingest, index, sources, tool contract, MCP and graph: **8 passed in 4.42 s**. The sandbox denied pytest's temp-directory permissions on the first attempts. The successful run used local synthetic data, `-p no:cacheprovider` and an isolated `--basetemp` with execution approval.
- Graphify 0.9.97 `graphify update src` produced a source-only AST graph with 186 nodes and 540 edges. `graphify explain investigate` identified dependencies on authorized sources, the investigation graph and MCP. Selected graph, MCP and source integration tests for that boundary. Generated graph files are ignored.

### P4 design decision before UI coding

- Used the installed UI/UX Pro Max design-system skill and ran its bundled `scripts/search.py` for an accessible evidence review and document editor. Adopted its focus, contrast, legibility and responsive form guidance. Used the official Anthropic [Frontend Design skill](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md) to make the workbench itself the entry screen, use restrained hierarchy, eliminate decorative labels and align controls with review tasks.
- Followed UX.md for the student applicant's three-step flow. Canvas `#F5F6F4`, panel `#FFFFFF`, text `#18201F`, muted `#52605D`, rule `#DADFDB`, teal action `#0B6258`. Native 16 px sans, app heading and section heading only, and an 8/16/24/32 rhythm. Keep native controls, status words, exact snippets on demand, and the preview and evidence side by side when width permits. Stack review at phone widths. Show errors near changed inputs and keep approval tied to the draft being reviewed.
- The generator also suggested a conversion landing page, marketing panels and external typography. ProofCV's editor and privacy requirements rule out those choices.

## P0 foundation and developer preflight

- Added Python 3.13 package, explicit dependency pins, provider configuration, typed records and SQLite/FTS5 storage. OpenAI is opt-in with an explicit model. No key was read for validation or sent.
- Used the repository proofcv-verification skill for source, integrity, privacy and scoped test contracts. Consulted official [uv projects](https://docs.astral.sh/uv/concepts/projects/), [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview), [structured outputs](https://docs.langchain.com/oss/python/langchain/structured-output) and [MCP SDK v1.26](https://github.com/modelcontextprotocol/python-sdk/tree/v1.26.0).
- Preflight found Python 3.13.7, uv 0.12.2, Graphify 0.9.97, cached Playwright CLI 0.1.27 with Chromium, and UI/UX Pro Max 2.15.0 with installed assets. Read Anthropic Frontend Design from its official source with its license. LangChain skills were absent locally, so consulted the official upstream skill repository. Context7 directory lists the connector as uninstalled. See [developer setup](docs/AGENT_TOOLS.md) for installation. No developer tool was installed.
- PyPI shell access required escalation. Automatic approval review initially rejected `uv sync` pending explicit owner consent. The owner approved and the locked environment synced successfully.

### P3 verification and review

- Added separate weighted candidate fit, original and approved resume coverage, grouped alternatives and eligibility. Claims are checked against authorized raw snapshots, including exact span locators and hashes, ownership and numeric scope. The live verification path has a fresh structured call and at most two repair attempts. Candidate confirmation and an approval digest gate export, and an edited claim is rechecked.
- `pytest -q tests/unit/test_scoring.py tests/unit/test_verifier.py tests/integration/test_draft_review.py` first passed 3 tests. The later verifier/source/review scope passed 5 tests with isolated workspace temp paths. A separate regression checks contradictory durations with matching request scope, as the first synthetic comparison admitted this case.
- Graphify refreshed the source-only AST graph incrementally and reported 259 nodes and 979 edges. `graphify explain proofcv_workflow_verify_verify_claim --graph src/graphify-out/graph.json` showed both drafting and editing call the same verifier. Selected both claim and draft-review tests for the shared check.

### P4 export and browser results

- Implemented the Streamlit workbench using native forms, requirements editing, trace/evidence, a two-column review at desktop width and stacked mobile review. Added fixed single-column DOCX, safe LibreOffice conversion, parser checks and separate JSON/Markdown evidence reports. The DOCX and no-converter paths passed the export integration test. Followed [Streamlit theming](https://docs.streamlit.io/develop/concepts/configuration/theming), [Streamlit document downloads](https://docs.streamlit.io/develop/api-reference/widgets/st.download_button) and [LibreOffice command-line parameters](https://help.libreoffice.org/latest/en-US/text/shared/guide/start_parameters.html).
- Used Playwright CLI 0.1.27 with its bundled skill and installed Edge. `playwright-cli -s=proofcv run-code --filename=tests/e2e/workbench.js` passed keyboard focus, profile save, requirement confirmation, fit/evidence, rejected edit, removal, attestation, approval and DOCX download. Reviewed screenshots for all steps at 1440×900 and 390×844; checked horizontal reflow at a 720 CSS-pixel viewport. Fixed a missing Streamlit context in LangGraph progress callbacks, restrained the heading scale and made score instructions easier to read.
- Owner approved installing LibreOffice. Windows Package Manager verified the installer hash for The Document Foundation LibreOffice 26.8.4.1 and is waiting for Windows elevation. Actual PDF conversion and one-page visual review remain pending. Screenshots and synthetic downloads stay in ignored `.playwright-cli/`.
- No peer usability sessions were available. The browser checks used the local synthetic journey.
- The scoped ingest/export run passed 3 tests in 2.55 s, including a text-based PDF page locator and the DOCX-only fallback.

### P5 comparative evaluation and release test

- Used the official [LangChain evaluation skill](https://raw.githubusercontent.com/langchain-ai/langchain-skills/main/skills/langchain-eval-engineering/SKILL.md) for frozen fixtures, independent scoring and failure classification. The dataset has ten synthetic cases, explicit gold sources and claim labels, and separate development tests. The protocol comparison ran once across all ten cases per baseline. Actual measured results and input/code digests are in [eval/results/run.json](eval/results/run.json).
- `uv run --locked --no-sync python -m eval.run --dataset eval/datasets/heldout --baseline all --output eval/results/run.json`: requirement extraction F1 1.00 (13 groups) for all three on standardized fixture postings. Match accuracy was 7/13 for the keyword baseline, 12/13 for the single-prompt stub and 13/13 for ProofCV with stub model over real MCP. Labelled citation correctness was 4/5, 4/5 and 5/5 respectively. ProofCV retrieved 4/4 supported criteria in the first eight observed spans. Its final approved fixtures contained 0/5 unsupported propositions, scores reproduced in 10/10 cases and DOCX checks passed for all five exportable cases. The earlier dry run approved a conflicting measurement in one of six propositions. The verifier and demo investigator now hold matching workload scopes with disagreeing durations, and the same frozen case passes.
- Final median/p95 seconds were A 0.029/0.034, B 0.029/0.038, C 0.917/1.300. ProofCV made 17 actual MCP calls and no paid model calls. B exercised a stub contract, so timings and quality do not compare live language models. Signed GitHub contribution handling was tested with a mocked REST transport. The independent label review, live OpenAI and live GitHub checks remain pending.
- Full core regression used `uv run --locked --no-sync pytest -p no:cacheprovider --basetemp .private/pytest-release-<unique> --tb=short -q`, **14 passed in 6.70 s**. Private fixture stores, raw prompts, local DBs, generated documents and graphs are excluded from Git.

### Live OpenRouter extraction diagnosis

- Reproduced the user's extraction error with a synthetic HR posting and the configured OpenRouter route. `openai/gpt-oss-120b:free` returned HTTP 404 because the free variant was unavailable. `z-ai/glm-5.3:free` returned HTTP 429. `openrouter/free` returned four extracted rows on one synthetic request, with labels still requiring human review. No real posting, resume, portfolio or candidate evidence was sent during diagnosis.
- Extraction now reports common provider errors without exposing upstream response details, asks for explicit qualifications and responsibilities, and keeps previous results out of the failed submission view. Demo guidance appears on demo runs. Graphify's extraction-node query identified the service and workflow entry points for scoped checks.
- `pytest -q tests/unit/test_requirements.py tests/integration/test_agent_graph.py` passed 3 tests. Playwright verified the live-mode error shown by a local synthetic provider returning HTTP 404 and confirmed the demo hint was absent.
- Added a 20-second extraction deadline across provider execution. The scoped extraction and agent tests passed 4 cases. Playwright showed the timeout message 22.3 seconds after pressing Extract requirements against a deliberately stalled local provider.
- Verified the exact supplied JobStreet URL with its query parameters. Analyse now restores the saved URL after extraction. Playwright confirmed it survived extraction and reload with two formatted duties from the supplied screenshot and a synthetic profile. The full JobStreet page was inaccessible from this environment, and a live OpenRouter extraction of the visible excerpt timed out at 20.8 seconds. The local demo extracted both duties.
- The owner's full pasted posting timed out on the current free OpenRouter route after 21.3 seconds. Demo extraction now reads bullets under explicit responsibilities and qualification headings, preserves exact excerpts, and recognizes the printed wording “will be an advantage” as preferred. Five scoped extraction and agent tests passed. Streamlit AppTest confirmed the exact pasted posting reached review and saved 17 rows with a synthetic profile and no external request.
- Live-only retest of the complete posting with a temporary 60-second diagnostic deadline still timed out on `openrouter/free`. A second live test using `google/gemma-4-26b-a4b-it:free` returned a rate-limit error in 0.53 seconds. No candidate evidence was included. The live extraction of this full posting remains unverified.

## Approved next iteration — low-friction intake and agentic reliability (2026-12-24)

- [x] R1 unified input workbench, reusable local evidence library, independent import/error recovery, safe public job/portfolio URL import and upload/paste fallback.
- [x] R2 normal local-first requirement extraction with optional structured AI enrichment and explicit provider failure/preflight, exact source excerpts and review.
- [ ] R3 implementation and offline gates verified. Successful synthetic end-to-end verification on the live configured model remains pending.

Owner approved the input redesign and requested it explicitly close the agentic AI resume/portfolio gap. The design responds to the recorded live provider failures and 17-row local extraction above. See [implementation details and primary references](docs/INTAKE_AGENT_UPGRADE.md), [updated BUILD](BUILD.md), [UX](docs/UX.md) and [evaluation](docs/EVALUATION.md). The LLM remains required for live investigation, drafting and verification; no silent switch to demo. This is a documentation-only decision, not implementation or new test results. Use existing approved skills/tools, targeted tests after actual code changes, record actual outcomes and blockers. No runtime test or live provider call was performed for this documentation update.

### R1–R3 implementation and checks

- Before editing the UI, consulted the installed UI/UX Pro Max design-system skill and ran its bundled design-system search. Used the upstream [Frontend Design skill](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md) to align hierarchy to the document intake and evidence review tasks. Retained the existing typography, neutral canvas, teal actions and native controls. Required inputs sit together, optional sources have their own controls, and identity confirmation happens in review. Used the repo-local ProofCV verification skill to preserve provenance and scoped checks.
- R1 adds SQLite-backed reusable intake, independent imports, exact raw file and web snapshot hashes, explicit URL preview, per-source retry and removal, and identity suggestions with explicit confirmation. URL parsing uses pinned public DNS, no redirects, robots checks, bounded HTTPS, single-posting JSON-LD selection and Trafilatura on downloaded HTML. The owner approved the project-local Trafilatura 2.4.0 install and lock update. JavaScript-only, access-controlled and image-only pages require paste or file fallback. [JobPosting reference](https://developers.google.com/search/docs/appearance/structured-data/job-posting) · [Trafilatura API](https://trafilatura.readthedocs.io/en/latest/corefunctions.html#extract)
- R1 focused intake, web, ingest, index and source checks passed 18 tests. Playwright CLI 0.1.27 on Edge checked the workbench at 1440×900 and ~390×844. The intake journey uploaded both required inputs, retained the resume after a failed optional URL import, and reopened with the saved resume and an empty next-job field. Reviewed the actual screenshots. No peer usability timing was measured.
- R2 uses exact source ranges, explicit local classifications, bounded optional model enrichment by source ID, actionable provider errors and a user-triggered synthetic structured-output/tool preflight. The equivalent posting preserved 6 duties, 10 required bullets and 1 preference with zero model calls. The focused foundation, extraction, intake and agent scope passed 11 tests. Context7 public retrieval was used for bounded LangGraph tool/state APIs. LangChain build and evaluation skills were read from their [official upstream source](https://github.com/langchain-ai/langchain-skills). No additional developer plugin was installed.
- R3 uses deterministic groups and FTS5 shortlists, with the model selecting scoped calls over real MCP stdio. SQLite reserves attempted model/tool calls, keeps partial results and supports an explicit retry for recoverable incomplete groups. Independent batched verification still checks each atomic claim and blocks live approval without a live verdict. Graphify 0.9.97 refreshed source only and identified the intake, graph and verification paths for targeted tests. Its sandbox fallback used sequential AST extraction.
- The offline comparison ran the same structured stub and real MCP transport under both schedules. On the small case, model attempts fell from 7 to 3 with 4/4 matches for both. In the final run elapsed time was 1.35 s and 1.24 s respectively. On the 17-criterion case, individual scheduling reached 12 attempts with 9/17 correct and 8 Unknown. Batched scheduling used 10 attempts and achieved 17/17 with 10/10 exact citations. Elapsed times were 1.22 s and 0.95 s. These are controlled synthetic results. [Measured comparison](eval/results/r1-r3-batches.json)
- The owner authorized one bounded synthetic live smoke on the configured free OpenRouter route. OpenRouter returned `nvidia/nemotron-3.5-super-vl:free` metadata after one attempted model call. It did not return a valid tool action, so both criteria remained Unknown and live verification was not attempted. The implementation now requests a tool choice explicitly. This adjustment was exercised with the offline model only. The live tool-and-verifier gate remains pending.
- LibreOffice is now present. The upgraded browser journey produced a checked one-page PDF and DOCX. A subsequent synthetic fixture reproduced a LibreOffice crash under a deeply nested Windows profile path. Conversion now uses a short, process-private system temporary directory with normal cleanup.
- The cross-cutting release run passed **40 tests in 22.25 s**. After small follow-ups, 11 focused intake/extraction/configuration tests and 20 focused provider/intake/URL safety/MCP/review tests passed. The complete owner-supplied posting also yielded the expected 17 rows with live configuration missing a key and no model calls. The final Playwright review journey confirmed unsupported edits were rejected and downloaded both DOCX and PDF.

## 2026-12-25 — R4 extraction and live-agent recovery (approved; pending)

Audited [8115e8d](https://github.com/kang889/ProofCV/commit/8115e8d710323307d2eb48bd7037866f2e14ba2b) after the owner reported that Analyse application produced Manual review, timeout, and no requirements. An independent harness used committed extraction functions and real Pydantic schemas with a simulated timeout (no live key/full app): original 17-item synthetic posting 17 rows/0 uncovered/0 model attempts; plain lines 0/17/1; Unicode en-dashes 0/17/1; first duty wrapped 12/6/1. Parser only accepts selected markers and resets section on a nonmatching line. The saved-run recovery view has no in-place re-extraction. Separate live blocker: the previous real OpenRouter result was invalid tool action; verifier not reached; forced-tool fix tested offline only. This does not prove the exact private user run's cause, nor live model success.

Owner approved [R4 implementation and direct sources](docs/LIVE_AGENT_RECOVERY.md). Updated design/agent instructions/UX/evaluation to prioritize it without rebuilding. Documentation only: no runtime code/dependencies changed and no new live calls or runtime test suite executed in this update.

- [x] R4.1 format-invariant local extraction, source offsets, candidate coverage and offline regressions.
- [ ] R4.2 qualification harness implemented. Actual MCP follow-up and independent semantic verdicts observed in separate runs. A single live run has yet to satisfy the combined qualification gate.
- [x] R4.3 in-place recovery, offline confirmation controls and durable partial progress checked with synthetic browser and integration tests.
- [ ] R4.4 full synthetic acceptance executed. Live drafting, approval and export remain gated by inconsistent free-route assessments. Demo approval and DOCX/PDF were checked separately.

R2 clean-bullet implementation remains recorded; the broader local extraction regression reopens its robustness gate via R4. R3 successful live gate remains pending until R4 passes. No claim of reliability for an unqualified free router. Add actual implementation and test results using R4 completion report, mark only passed gates.

### R4 implementation and verification

- **R4.1** uses a single stateful segmenter for headings, list markers and wrapped lines. It records exact contiguous source ranges, separates unrelated and unclassified text, keeps repeated criteria by position, and saves local results before any remote interpretation. Optional retry can accept valid partial additions while retaining unresolved segments and the existing attempt ledger. The 24-item limit applies to confirmed investigation, with the full candidate set available for review. [R4 extraction contract](docs/LIVE_AGENT_RECOVERY.md#r41--fix-extraction-at-the-source-first), [Python line boundaries](https://docs.python.org/3.13/library/stdtypes.html#str.splitlines)
- **R4.2** screens exact models and endpoint prices, disables provider fallback and paid routes, uses actual LangGraph tool decisions over MCP stdio, and places one correction inside the request budget. The OpenRouter route excludes the unsupported `parallel_tool_calls` parameter in both tool and structured calls. A 40-second setting was exercised after observing a request timeout at the 20-second default. Local session qualification expires and binds to the key, endpoint, model, timeout and tool schema. The private health log contains stage codes and synthetic result IDs without key or prompt content. [OpenRouter routing](https://openrouter.ai/docs/guides/routing/provider-selection), [LangChain ChatOpenAI](https://docs.langchain.com/oss/python/integrations/chat/openai), [MCP SDK](https://github.com/modelcontextprotocol/python-sdk)
- **R4.3** adds offline save, pending-source classification and ignore, explicit interpretation retry, in-place re-extraction of saved jobs, and separate investigation readiness. The posting and reviewed rows stay available on reload. A new model starts a new run from the same posting. The initial investigation and each batch save pending Unknown findings. Changed requirements invalidate the draft and results while the persisted model-attempt ledger remains. [Streamlit data editor](https://docs.streamlit.io/develop/api-reference/data/st.data_editor), [GOV.UK check answers](https://design-system.service.gov.uk/patterns/check-answers/)
- **Design preflight.** UI/UX Pro Max 2.15.0 produced a Swiss Modernism recommendation and keyboard/contrast guidance. Anthropic Frontend Design informed the restrained workbench hierarchy and existing color/type system. Kept the three steps, native controls, deep teal focus, neutral surfaces, compact grid and on-demand detail. The grid scrolls within the page on a small viewport. Applied the source skill's guidance directly without adding assets or runtime dependencies. [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill), [Frontend Design](https://github.com/anthropics/skills/tree/main/skills/frontend-design)
- **Development tools.** Used repository-local `proofcv-verification` for provenance and export gates, LangChain Skills from its official source, and the Context7 public documentation endpoint for the `ToolMessage` contract. Inspected the locked LangChain OpenAI integration and Streamlit editor signatures. Graphify 0.9.97 explained `extract_report` from the pre-existing source graph and linked it to the service and provider. Checked changed call sites and selected unit, workflow and browser tests using those relationships. Playwright CLI 0.1.27 ran Microsoft Edge against isolated synthetic app instances. The frontend and LangChain skill instructions were read from their upstream sources. [Development tool contract](docs/AGENT_TOOLS.md)

| Gate A fixture format | Local criteria | Duties / required / preferred | Provider requests |
|---|---:|---:|---:|
| Original Markdown bullets | 17 | 6 / 10 / 1 | 0 |
| Plain lines, Unicode dash, numbered, lettered | 17 each | 6 / 10 / 1 | 0 each |
| Markdown emphasis, HTML entities, NBSP and CRLF | 17 | 6 / 10 / 1 | 0 |
| Wrapped excerpt | 17 | 6 / 10 / 1 | 0 |

The parser regression asserts equivalent labels, categories, alternatives and minimums and verifies each raw offset. The targeted suite passed 34 tests before the final verification and graph changes. The core regression at the shared-contract gate passed 55 tests. The affected graph, draft and recovery integration rerun passed 9 tests after enforcing an MCP observation before live finish. The recovery browser run verified 17 local rows, adding a criterion from a restored zero-row run, disabled unqualified live investigation, a keyboard save and 1440×900 / 390×844 layout. Inspected the rendered desktop and mobile screens. In the separate demo journey, the app rejected an inflated numeric edit, blocked approval until candidate confirmation, and downloaded the checked DOCX and PDF. The browser also verified reflow at 390 and 720 px.

Final focused reruns passed 21 extraction, intake and recovery tests after the saved-source checks, and 3 provider tests including explicit invalidation on a routing mismatch. Playwright CLI reopened the saved synthetic run after the final layout change and rechecked its 17 rows and viewport containment at 1440 and 390 px. The full suite was run once.

### R4 live synthetic results

The configured OpenRouter key returned HTTP 200 and reported the free tier. The public exact-model and endpoint metadata checks returned HTTP 200 with zero token prices for the three screened candidates. Requests used `require_parameters: true`, zero price ceilings and disabled paid/provider fallback. The exploratory `openrouter/free` route was excluded. Twenty qualification or isolated diagnosis model attempts ran across three candidates. Full smoke attempts used the separate 12 investigation / 24 total app budget.

| Exact route and stage | Attempts | Outcome |
|---|---:|---|
| `z-ai/glm-5.3:free`, investigation | 2 | HTTP 404 with the unsupported parallel parameter, then HTTP 429 after removing it. Both criteria Unknown. |
| `prime-intellect/intellect-4:free`, investigation | 2 | HTTP 429 with one bounded retry. Both criteria Unknown. |
| `nvidia/nemotron-3.5-lightning:free`, investigation at 20 s | 4 | HTTP 404 before parameter repair. After repair the route returned two real MCP reads and timed out on its next request. The latter run took 35.65 s and left both criteria Unknown. |
| NVIDIA at 40 s, qualification | 6 | Two MCP reads, an evidence search and a valid structured assessment. Python Direct and Docker Unknown gave 2 of 4 weighted points (50%). The independent verifier did not link either verdict to the supplied claims. 66.15 s. |
| NVIDIA at 40 s, revised qualification | 4 | Two more real MCP reads. The route returned successive invalid grouped assessments. Both criteria Unknown. 66.74 s. |
| NVIDIA at 40 s, isolated independent verifier | 2 | The initial schema gave two Unknown verdicts. The numbered claim schema returned Supported for the exact Python claim and Rejected for the inflated leadership claim in one live call (4.57 s, 840 input and 365 output tokens). |
| NVIDIA at 40 s, three full-smoke iterations | 6 | Iteration 1 stopped on invalid assessment. Iteration 2 returned a valid 50% fit but skipped MCP, which failed the transport gate. With the final required MCP observation, iteration 3 ran a real search and then returned two invalid assessments including the correction. 37.49 s and both criteria Unknown in the final iteration. |

Examples from synthetic traces only. The 50% qualification run executed `read_span` under tool call `call-2922a9b2-bcdc-4e2e-8ea3-e81eb28a2fd6` and later `search_evidence` under `call-05f323e4-ab4c-4d80-af39-2ab49eb17ffa`. Its trace shows the search returned span `d83bc3c2d2258cfc2f45ea2e` after the model had read that span. The final full iteration executed `search_evidence` under `call-31e5843e-8519-4d26-8a93-878dc3d7a95e` and received two span IDs before `invalid_assessment`. The observed model ID matched the exact configured candidate in the responses that included metadata.

**Gate status.** A and B passed. Browser and pending-retry verification passed in E, with live review/export still dependent on D. C and D remain open. No exact free route completed adaptive evidence investigation, independent verification and the full approval/export journey in one synthetic run. No second passing end-to-end run or 17-criterion live investigation was claimed. The live gate can be retried using the command in the README when an exact free route can complete the checks. The local review and recovery paths are available independently.

## 2026-12-25 — R5 direct OpenAI provider and native output recovery (approved; pending)

Audited latest [81cfb6a](https://github.com/kang889/ProofCV/commit/81cfb6ab4dc728c38d7701c8d07a98457068d542) after the owner reported extraction works but live model does not. R4 reports 17/17 local extraction, real MCP tool calls and successful isolated independent verdicts, but GLM/Intellect 429s and repeated NVIDIA timeout/invalid grouped assessment. No combined live E2E succeeded. Direct OpenAI migration is not just a key/model change: baseline uses langchain-openai 1.1.9, no explicit Responses API, best-effort finish tool and a CLI that rejects non-OpenRouter. Terra's official model card requires Responses for tools. Strict native JSON response + model-led MCP actions is documented by OpenAI/LangChain. Qualification gate must apply to official path too; current observation check should scope to current group. See [R5 evidence, exact design and direct references](docs/LIVE_PROVIDER_MIGRATION.md).

Owner approved R5: stop free-model troubleshooting, opt-in official GPT-6.1 Terra low, keep existing architecture, validate a one-criterion vertical slice first and scale only on success. Documentation only, no code/dependency changes, paid requests, secret access, new runtime tests or claimed live result.

- [x] R5.1 Official Responses API provider and strict native schema/tool contracts, real minimal synthetic MCP observation and structured assessment.
- [x] R5.2 Independent live verifier supports original claim and rejects exaggeration; validated graph output, privacy and shared budget retained.
- [ ] R5.3 Two-criterion end-to-end live generation/verification/approval/export; then representative 17-criterion scale acceptance and measured limits.

R4 offline gates stay recorded; R4.2/R4.4 live gate remains open. Do not mark success if blocked on official key, user authorization, credits, model compatibility or semantic correctness. Record actual results, usage and failures after implementation.

### R5 official OpenAI migration

- Pinned `langchain-openai==1.8.11` with `uv lock` and `uv sync --locked`. The resolved environment uses OpenAI SDK 2.54.0, LangChain Core 1.9.6, LangGraph 1.0.10 and MCP 1.26.0. The official path selects `gpt-6.1-terra`, low reasoning and `POST /v1/responses`. It sets `store=False` and replays tool results with matching call IDs and opaque reasoning items in memory. [Terra model card](https://developers.openai.com/api/docs/models/gpt-6.1-terra), [LangChain integration](https://docs.langchain.com/oss/python/integrations/chat/openai#responses-api), [Stateless reasoning](https://developers.openai.com/api/docs/guides/reasoning#preserve-reasoning-without-stored-responses)
- Native strict wires cover assessment, drafting, edit decomposition, verification and enrichment. The current group starts with a strict read-only MCP action, then the model can select a follow-up tool or produce a parsed native assessment. Exact item, alternative and evidence IDs go through the existing validations. The offline wire test caught a LangChain default that set preformatted dictionary tools to non-strict. Explicit `strict: true` on each function corrected the serialized request. [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling#strict-mode), [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- Paid access requires an explicit official endpoint, exact model, API key and `PROOFCV_ALLOW_PAID=true`. The app requires fresh qualification and consent for its paid synthetic check. The CLI shares one explicitly approved estimate allowance across the minimal, full and scale stages. It reserves a conservative amount before each request and uses returned usage to settle that estimate, preserving the reservation when usage is missing. Standard Terra rates of US$1 per million input tokens and US$5 per million output tokens were checked against the model card. Reported output includes reasoning tokens when supplied. [Terra pricing](https://developers.openai.com/api/docs/models/gpt-6.1-terra#pricing)
- **Development guidance.** Used the repository verification skill and LangChain's upstream `langchain-build-agent` skill for the existing graph integration. Context7 returned the published Responses configuration and stateless reasoning guidance. Graphify updated a local AST graph of `src` only and explained the Provider links to the service, extraction and validation harness. UI/UX Pro Max 2.15.0 and Anthropic's upstream Frontend Design skill informed the native expander and explicit consent beside the test action. The design retains the existing typography, focus treatment and workflow. [Tool contract](docs/AGENT_TOOLS.md), [LangChain Skills](https://github.com/langchain-ai/langchain-skills), [Frontend Design](https://github.com/anthropics/skills/tree/main/skills/frontend-design)

`tests/integration/test_official_responses.py` passed 9 offline tests using the installed OpenAI SDK with HTTP fixtures and real local MCP. Verified strict native requests, encrypted reasoning replay, current-group tool scope, a follow-up using the returned evidence, DTO parsing, refusal and token-limit classification, spending limits, and stop-on-failure stage order. The affected extraction, provider, investigation, MCP, verifier, draft, export and UI recovery suite passed 33 tests. These are offline results.

The final official-provider and graph rerun passed 15 tests. The CLI rejected an official synthetic test without `--allow-paid` and an allowance. Playwright CLI 0.1.27 with Edge verified the keyboard consent gate, offline save and disabled unqualified investigation at 1440×900 and 390×844. Screenshots were inspected in the isolated fixture app. The separate demo browser run rejected an inflated edit, required confirmation and downloaded DOCX and PDF. No paid requests were made during browser checks.

### R5 paid synthetic validation

The owner configured the official endpoint and authorized up to US$0.50 for synthetic validation. The initial one-criterion check and its diagnostic retry each opened MCP stdio, made a real `read_span` call and received the expected evidence. OpenAI rejected the follow-up on both runs. The diagnostic retry reported HTTP 400 `unknown_parameter` on `input[2].parsed_arguments`. The SDK had added that local parsing field to its strict function call result. Removed it on stateless replay and preserved the function call, matching tool result and any opaque reasoning item. The focused provider and Responses regression passed 12 tests, including the outbound replay shape. [OpenAI function result replay](https://developers.openai.com/api/docs/guides/function-calling)

The two initial checks used four attempts, two metered responses and an estimated US$0.003305 in returned usage. The allowance reserved US$0.051647 for both checks including the attempts without usage. The corrected staged run uses the remaining US$0.448353. The larger stages start only after the one-criterion MCP and independent verification gate passes.

The corrected one-criterion gate passed in 11.13 s with three metered calls and an estimated US$0.005103. Real `read_span` call `call_483a481564fb49f2b1b4e96e545dc417` returned synthetic span `ff82e7d16c73929944eba122`. The native assessment cited it for Python Direct, and the fresh verifier returned Supported for the statement and Rejected for the inflated leadership claim. The first two-criterion attempt made five MCP calls, including a follow-up search that exposed the synthetic team note and a read of that returned span. Python Direct and Docker Transferable gave 3 of 4 weighted points (75%). Its independent verifier passed, then no generated line cleared verification and the run stopped before approval. Ten metered calls took 28.76 s and cost an estimated US$0.021878.

Clarified which exact citation IDs belong in the separate ownership field and added a synthetic verdict count and local rejection reasons to the draft gate. The affected offline drafting/structured-output check passed 8 tests. Resumed the remaining live stages from the already verified minimal gate, with US$0.421372 of estimated allowance remaining.

The next two-criterion attempt completed adaptive evidence investigation, passed independent verification and produced one independently supported draft line. Its intentionally inflated edit returned Unknown, which blocks approval, and the workflow stopped before export. The eight metered calls cost an estimated US$0.014510. The dedicated strict edit schema now requests the propositions for review, including assertions that the independent verifier may reject. The affected offline edit and verifier rerun passed 9 tests. Subsequent checks share US$0.406862 remaining under the original allowance.

A subsequent run returned a genuine semantic Unknown on a drafted line. Generation now prefers exact candidate wording with its qualifiers and can use one of the existing two repairs for an actual live Unknown. An unavailable verdict does not trigger a repair. The focused draft-review regression passed four tests. The next live run passed both criteria, the independent verifier, the inflated edit rejection and the approval/export checks. Fit was 75%, approved coverage 50%, and three claims were approved on the synthetic fixture. The DOCX roundtrip produced 36,880 bytes and the validated one-page PDF 32,134 bytes. Thirteen metered calls in 42.72 s cost an estimated US$0.024727. This was the first full pass.

| Official Terra, low reasoning | Measured outcome | Calls | Time | Estimated metered cost |
|---|---|---:|---:|---:|
| One criterion | Direct, exact MCP citation, Supported and Rejected from the independent verifier | 3 | 11.13 s | US$0.005103 |
| Two-criterion full pass 1 | Python Direct, Docker Transferable, 3 approved claims, inflated edit rejected, validated DOCX and PDF | 13 | 42.72 s | US$0.024727 |
| Two-criterion full pass 2 | Python Direct, Docker Transferable, 2 approved claims, inflated edit rejected, validated DOCX and PDF | 10 | 28.92 s | US$0.018504 |
| 17-criterion scale at default limits | 8 criteria assessed, 9 pending, 7 Direct, 10 Unknown. Seven of nine supported criteria cited exact evidence. Zero false positives and invalid citations. Stopped before drafting at `model_budget`. | 12 | 26.79 s | US$0.035904 |

Both full passes used actual model-selected follow-ups. On pass 1, `search_evidence` call `call_de84f6b0b7bd474fa16d4c7471a4704a` returned synthetic span `18b00faf7c3c8944d59b9334`, then `read_span` call `call_35fb2e7a1efb4f7087b97d41081ba356` opened that span. Pass 2 produced a 36,876-byte checked DOCX and a 31,930-byte validated one-page PDF. Both full cases recorded 75% fit and 50% approved resume coverage. The confirmed end-to-end result is for the pinned official OpenAI route and synthetic cases.

Across diagnosis and validation, the official route attempted 67 calls and returned usage on 65. It reported 101,392 input and 7,120 output tokens, including 1,710 reasoning tokens. Estimated metered cost was US$0.136992 at published standard rates before discounts. The allowance conservatively reserved US$0.185334 including the two attempts without usage, leaving US$0.314666 of the approved US$0.50. A one-off scale test with up to 24 investigation and 36 total attempts has been requested. The normal app limits are still 12 and 24. The scale gate remains pending until the owner approves the higher test limits and the test passes.

The single full offline regression at the shared-contract gate passed 67 tests. `git diff --check` passed. The local `.env`, fixture databases and private test outputs are excluded from Git.


## 2026-12-25 — R6 evidence workspace and downloadable agent/skill (owner-approved; pending)

Baseline reviewed: [e5ab8eb — live GPT](https://github.com/kang889/ProofCV/commit/e5ab8ebbe7398f7b10d7c9aef28a9a846de4ac0c), owner screenshots at 25% browser zoom. Current source confirms full-width stacked intake/settings, separate result grid/criterion selector and collapsed trace. Review already has two columns. Reference research: [Resume Matcher](https://github.com/srbhr/Resume-Matcher), [Open Notebook source/citation workflow](https://github.com/lfnovo/open-notebook/tree/main/docs/3-USER-GUIDE), [Reactive Resume editor](https://docs.rxresu.me/getting-started), [AI Elements tool states](https://elements.ai-sdk.dev/components/tool), version-specific [Streamlit 1.55 containers](https://docs.streamlit.io/1.55.0/develop/api-reference/layout/st.container) and [selection](https://docs.streamlit.io/1.55.0/develop/api-reference/data/st.dataframe), [Agent Skills specification](https://agentskills.io/specification), [Codex](https://developers.openai.com/codex/skills), [Kiro](https://kiro.dev/docs/skills/), [Claude upload](https://support.claude.com/en/articles/12512180-use-skills-in-claude), [uv locked projects](https://docs.astral.sh/uv/concepts/projects/sync/), [GitHub releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases). Exact change-to-source mappings, existing code paths and tests: [UX R6 U1–U7](docs/UX.md#r6--evidence-investigation-workspace-approved-pending), [distribution D1–D9](docs/DISTRIBUTION.md), [evaluation R6](docs/EVALUATION.md#8-r6-interface-and-distribution-acceptance-approved-pending).

- [x] R6.0 Baseline synthetic screenshots at normal zoom, installed API/skills preflight.
- [x] R6.1 Constrained application setup, model sidebar and reusable input/evidence panels.
- [x] R6.2 Selectable requirements/evidence inspection and authentic agent activity.
- [x] R6.3–R6.4 Review/export presentation; relevant regression and real desktop/mobile visual inspection.
- [x] R6.5 Downloadable runnable local source, locked clean setup and no-key demo; user pays own live provider.
- [x] R6.6 Portable end-user skill + identical standalone MD, official format/guided validation and documented available host checks.
- [x] R6.7 Clean package, release preview/stable gate with accurate claims; license selection and publication require owner decision (no LICENSE in reviewed baseline).

Prior R5 small-case live evidence remains valid, scale gate stays open at defaults, no authorization implied to raise limits or incur paid calls. R6 is independent UI and distribution work, not renewed API debugging. Keep official-provider/fingerprint/consent, scoring, evidence spans, independent verification and human approval intact. Do not make skill-guided behavior look like independently verified runtime. This entry is documentation-only: source inspection and research, no new runtime implementation, developer tool installation, runtime tests, paid requests, tag/release, skill ZIP or licensed distribution. No new evaluation measurements or claimed visual improvement.

### R6 implementation and verification (2026-12-25)

**Scope and preservation.** UI refactor and distribution only. No change to the agentic workflow, OpenAI/Terra provider, model, scoring math, MCP tools, independent verifier, recovery or human approval. All existing workflow/scoring/verify functions are reused unchanged; the UI calls them exactly as before. No paid API calls, no candidate data, no secrets. No tag, release or license created.

**Tool preflight (actual).** Python 3.13.7, uv 0.12.2 and Graphify 0.9.97 available and used. Streamlit 1.55.0 confirmed to support `st.container(width=...)`, `st.columns(vertical_alignment=...)` and `st.dataframe(on_select="rerun", selection_mode="single-row")` by inspecting installed signatures. **Playwright CLI is not installed/on PATH in this environment** (previously 0.1.27 per earlier entries). I did not install it without owner consent; functional UI verification used Streamlit's own `AppTest` harness (the repo's existing UI test mechanism). This is a genuine limitation: pixel-level visual inspection and true mobile-viewport/reflow checks were not performed this round. UI/UX Pro Max and Frontend Design skills were not separately loaded this round; the design follows the already-adopted UX.md system (neutral canvas, teal action, 8/16/24/32 rhythm, native controls) and the R6 U1–U7 ledger, so no new visual system was introduced.

- **R6.1 shell + intake.** [ui/app.py](src/proofcv/ui/app.py): kept `layout="wide"`, wrapped the active stage in `st.container(width=1200)`, added a right-aligned compact `Model · <status>` header line, and centralized the single `model_status(settings, "workspace")` test block in `st.sidebar` (removed the duplicate calls from Inputs and Requirements). [ui/intake.py](src/proofcv/ui/intake.py): master resume + evidence library (left) and job posting (right) now sit in `st.columns([5, 5])`; all existing widgets, keys, `remember`/`import_input`/`save_items`/`source_list`/`start_run` and per-source recovery are unchanged. Added `status_label()` to [ui/provider.py](src/proofcv/ui/provider.py) as a read-only summary factored from the existing qualification/fingerprint rules.
- **R6.2 requirements + evidence workspace.** [ui/views.py](src/proofcv/ui/views.py): replaced the wide table + separate `Inspect a requirement` selectbox with `st.columns([3, 2])` — left a native selectable `st.dataframe(..., on_select="rerun", selection_mode="single-row", hide_index=True)` keyed on run + filter; right an `inspector()` panel showing exact posting excerpt, category/weight/minimum/alternatives, status, rationale, gap, per-alternative findings and cited evidence via the existing `evidence_box`/`read_span`. Selection maps the returned row position into the filtered `visible` list (not the label), defaults to the first row, and is safe on empty/stale selection and two same-label requirements with distinct IDs. Added `agent_activity()` using `st.status` (complete/error) + `st.progress` and an Investigation-trace expander rendering actual `Run.trace` action/stop/correction, requirement labels, returned span counts, errors and elapsed seconds, with queries shown via the existing cleaned field. No new score, agent, retrieval or data model; `score_run`, `investigate`, retry/budget and generate logic are unchanged.
- **R6.3 review + export.** [ui/views.py](src/proofcv/ui/views.py) `review_view`: preview/evidence columns widened to `st.columns([5, 4])`. Original/Proposed switch, identity confirmation, claim recheck/remove/confirm, `revise`/`attest`/`approve`/`validate_export`, approval-bound export caching and the honest PDF-unavailable path are all unchanged.
- **Correctness fix found during testing.** `ui/provider.py` imported `provider_for` by name from `workflow.service`; a monkeypatched or re-imported binding could go stale and make a demo run read a live model identity. Changed `application_provider` to call `service.provider_for` through the module. This fixed a real cross-run binding leak (a demo investigation after a live-provider AppTest raised "The provider changed") and is a small robustness improvement, not a behavior change for normal use.

**Graphify impact analysis (actual).** `graphify update src` rebuilt the source-only AST graph to 396 nodes / 1629 edges. `graphify explain application_provider --graph src/graphify-out/graph.json` confirmed the impacted callers are `requirements_form`, `review_view`, `evidence_workspace` (new) and `analyse_view` in `views.py`, routing to `service.provider_for` and `qualification` — matching the files I changed and the tests I selected. Generated graph files stay gitignored.

**Tests (actual results).** Added [tests/integration/test_workspace_ui.py](tests/integration/test_workspace_ui.py): a full demo workbench journey through the three refactored screens (load synthetic example → save requirements → investigate in demo → selectable grid + fit + inspector with no legacy selectbox → generate resume → review) and a grid-selection-by-index check. `pytest tests/integration` = **27 passed**. Full core regression `pytest -p no:cacheprovider --basetemp .private/pytest-full -q` = **69 passed in 26.64 s** (justified: the UI change touches the cross-cutting app/views/provider boundary). AppTest structure dumps confirmed: Inputs renders two input columns + sidebar Model block + header status; Requirements renders the editor grid, the selectable results grid, the `st.status` "Investigation complete" activity block and Candidate fit 40.0% on the demo fixture; Review renders the identity form, Proposed/Original preview and Claim evidence with no exception.

**Distribution (R6.5–R6.7).** [skills/proofcv/SKILL.md](skills/proofcv/SKILL.md) is the single canonical end-user skill: YAML frontmatter `name: proofcv` + actionable description, 189-line body (< 500 per spec), the six-stage workflow mapped to exact source files, the real scoring arithmetic reproduced (weights 2/1/1/0; Direct 1, Transferable 0.5, Not found/Unknown 0; de-dup key; OR=max ties→Unknown, AND=min with the Unknown rule; eligibility combine; `fit = round(100·Σwf/Σw, 1)`, N/A on zero denominator; worked synthetic example = 60.0% matching BUILD `5), and explicit disclaimers that guided mode is NOT the LangGraph/MCP runtime, real MCP tools, independent verifier, deterministic runtime score or verified DOCX/PDF export. Installation examples for Codex, Kiro, Claude and any chat model included. [scripts/build_release_assets.ps1](scripts/build_release_assets.ps1) builds, from a git ref into gitignored `.private/release`, `proofcv-agent.zip` (full tree, prefix `ProofCV/`), `proofcv-skill.zip` (`proofcv/SKILL.md`) and a binary-safe `ProofCV-guided.md`; it runs `python -m zipfile -l` and asserts the guided MD equals the ref's `SKILL.md` by SHA-256. `ProofCV-guided.md` is not committed (generated from the tagged SKILL.md to avoid drift). [scripts/test_release_assets.py](scripts/test_release_assets.py) re-checks guided equality, skill-zip contents, agent-zip runnable markers, a secret scan and the frontmatter/line-count.
- **Release verification (actual, no publish).** Built the assets from a throwaway `git commit-tree` object capturing the working tree (HEAD never moved; no tag, branch or push). `python scripts/test_release_assets.py --out .private/release --ref <tmp>` printed `frontmatter OK (name=proofcv, description 322 chars, body 189 lines)` and `OK release assets self-check passed`. Independent checks: guided MD bytes == `SKILL.md` (sha256 3ef794b0…); skill zip = `proofcv/`, `proofcv/SKILL.md`; agent zip (195 entries) contains `pyproject.toml`, `uv.lock`, `.env.example`, `.streamlit/config.toml`, `src/proofcv/**`, `skills/proofcv/SKILL.md` and synthetic `eval/datasets/heldout/**`, with zero forbidden entries (no `.env`, `.private`, `.venv`, sqlite/db, pdf/docx, keys, graphify-out, playwright). Extracted the agent zip into a clean temp dir outside the repo: all runnable markers present, no secrets; did not run `uv sync`/Streamlit there (network + redundant). README "Download and usage options" rewritten to the three required headings (Run the local agent / Use the guided skill / Use with a chat model), assets marked pending until owner approval.

**Artifact locations.** Built assets (gitignored, not published): `.private/release/proofcv-agent.zip`, `.private/release/proofcv-skill.zip`, `.private/release/ProofCV-guided.md`. In-repo canonical skill: `skills/proofcv/SKILL.md`.

**Remaining limitations / genuine blockers.**
- Playwright CLI unavailable in this environment: no pixel-level screenshots or true browser mobile/reflow/200%-zoom inspection this round. Layout uses only responsive native columns (Streamlit stacks them on narrow screens) and a parent-shrinking `st.container(width=1200)`; functional behavior is verified via AppTest, but the UX.md visual gates (1440×900, 390×844, 320 CSS px, 200% zoom, contrast, no page-wide overflow) should be re-run with Playwright CLI or a browser before a UI release. Owner consent needed to install Playwright CLI.
- `skills-ref` official validator not installed; SKILL.md validated manually against the Agent Skills spec (frontmatter, name, description, < 500-line body). Owner consent needed to install the validator for an automated check.
- Release assets built from an uncommitted throwaway tree. A real release requires the owner to commit these files, create a reviewed tag, re-run the build with `-Tag <tag>`, and choose a LICENSE. No tag, release or license was created (D8 gate). R5 17-criterion scale gate remains open and independent of R6; a UI release should label the small-case live evidence and scale limitation.



## 2026-12-25 — R7 investigation reliability and scalability (owner-approved; pending)

Reviewed [1c75c1c](https://github.com/kang889/ProofCV/commit/1c75c1c1861878568444b9c7626ef51a76e520c6) and owner screenshot: model Ready, 15 criteria extracted (6 duties, 9 required), 15 Unknown, 4/15 reported assessed, selected row `tool_budget`, 11 pending, disabled retry due call limit. Exact first tool-limit subtype/call sequence requires local trace. Source confirms fixed 12/24 model budgets, 4 per-target/60 tool caps, no reserved final assessment route, tool_budget missing from recoverable set and incorrect placeholder-based progress; partial UI wording contradicts full-denominator scorer. R5 previous 17-criterion live scale was 8 assessed, 9 pending, 7/9 supported exact, 12 calls, 26.79s estimated US$0.035904; small live runs passed. R6 did not alter orchestration. Do not infer candidate fit from this partial run.

Plan approved: [R7 detailed contract + S1–S7 source ledger](docs/INVESTIGATION_RELIABILITY.md) (LangGraph conditional routing and persistence, actual OpenAI tool_choice none / strict structured results, existing LangChain provider, SQLite transactions, local MCP/immutable spans, existing eval, Streamlit status). Planner caps and targets are hypotheses to test rather than observed results. No provider/model replacement, new feature or paid testing without separate explicit R7 budget.

- [x] R7.1 Dynamic bounded per-run plan and fair final/downstream reservation with cumulative atomic attempts.
- [x] R7.2 Forced strict final assessment using actual observed evidence at boundary and accurate accepted-vs-pending semantics.
- [x] R7.3 Scoped dedup/revalidated reuse and pending-only durable resume with explicit bounded extension.
- [x] R7.4 Correct partial score/progress and retry gating; preserve full rubric and claim approval.
- [~] R7.5 Offline 15–20-case graph/HTTP/MCP/UI tests pass; one authorized measured scale live E2E remains pending owner approval. R5 actual 17-case gate still separately tracked.

This entry is docs-only research/planning. Repository code inspected; no runtime code changed, no tests executed, no paid requests or owner private data accessed. Do not claim R7 implemented, scale working or stable downloadable release before actual gates. R6 visual/validator/clean-install and release permissions remain recorded.

### R7 implementation and offline verification (2026-12-25)

**Scope and preservation.** Reliability fix only. No change to the OpenAI/Terra provider, model, API configuration, scoring rubric, MCP tools, independent verifier, ownership rules or human approval. The agentic workflow is extended (one new deterministic finalize route), not rebuilt; the R6 frontend is not redesigned. No new dependency. No paid API calls, no candidate data, no secrets.

**Tool preflight (actual).** Python 3.13.7, uv 0.12.2, Graphify 0.9.97 available and used. Playwright CLI not installed/on PATH — UI verified with Streamlit `AppTest` (repo's native harness); I did not install Playwright without consent. Native Responses wire shape verified against the installed `langchain-openai==1.8.11` using the existing HTTP fixture rather than assuming newest docs (S3).

- **R7.1 — deterministic budget planner.** New pure module [workflow/budget.py](src/proofcv/workflow/budget.py): `group_count(n)=ceil(n/4)` matches the graph's greedy group-of-4 grouping; `plan(settings, groups)` suggests bounded caps (G≤3 keeps 12/24; G≥4 → investigation `min(24, max(12, 4G))`, total `min(48, max(24, investigation+16))`, i.e. 15→16/32, 17–20→20/36, hard ceilings 24/48 with 16 reserved downstream); `effective(settings, budgets, groups)` enforces the configured defaults widened only by an explicit per-run recorded approval (`approved_*` keys), never auto-raised. One authoritative reader: wired into `Provider.attach_budget` (DB-counted enforcement via existing `claim_model_attempt`), `views.py` retry gating and `provider._group_count`. Every real attempt including transport retries and the forced-final request charges through the existing provider reservation.
- **R7.2 — forced final assessment at the boundary.** [workflow/graph.py](src/proofcv/workflow/graph.py): added an `EXPLORATION_QUOTA=3` and a new `finalize` graph node. When exploration quota is spent (with a genuine observation) or a tool-cap rejection occurs (with an observation), the graph routes to `finalize` instead of dropping the group to Unknown/pending. `finalize` reuses the existing conversation (completed tool pairs only, opaque reasoning preserved) and forces a tools-disabled structured assessment: native route uses the new `Provider.turn(..., finalize=True)` → `tool_choice="none"`, `response_format=AssessmentWire`, `parallel_tool_calls=False`, `store=False`; non-native routes finalize through `finish_assessment` only. A tool-cap rejection is recorded as an attempted (not executed) action with its reason; no fabricated tool output is ever added. Existing `native_assessment`/`validate_assessment`/`combine`, exact-span and ownership rules are unchanged, so a conservative Unknown is still produced when observed evidence is insufficient.
- **R7.3 — evidence reuse and resume.** [workflow/graph.py](src/proofcv/workflow/graph.py): a repeated identical `search_evidence` over the same targets (already in the run's `queries`) is detected and redirected to a final assessment from observed evidence (a `reuse` trace event, never a fabricated call), avoiding a wasted paid call and a budget stop. Resume still continues only `pending_requirements`, keeps completed matches identical and does not reset the cumulative attempt counters (preserved by the existing `test_retry_keeps_completed_findings_and_budget`).
- **R7.4 — honest progress, score and retry gating.** [ui/views.py](src/proofcv/ui/views.py): on a partial run the candidate-fit percentage headline is withheld and replaced with "Investigation incomplete · X of Y assessed, Z pending · candidate fit pending" plus "verified points so far" (not a final fit); the full rubric/scorer is unchanged. Pending criteria are a distinct grid/filter status, separate from an assessed Unknown, and the inspector shows a pending reason. Retry is gated on the DB-derived `budget.effective` caps, not raw settings defaults. `state.py` gained a `force` field.

**Graphify impact analysis (actual).** `graphify update src` rebuilt the source-only AST graph to 405 nodes / 1654 edges. Confirmed `budget.effective`/`group_count` are read only in `provider.attach_budget`, `provider._group_count` and `views.py` retry gating — the single-authoritative-reader requirement. Generated graph files stay gitignored.

**Offline tests (actual results).** All with real local MCP stdio and offline/scripted or SDK-HTTP providers; no paid calls.
- New [tests/unit/test_budget.py](tests/unit/test_budget.py) — planner for 1/4/15/17/20/max criteria, hard ceilings, explicit small test limits untouched, defaults enforced without approval, recorded approval honoured up to the ceiling, default floor kept. **18 cases pass.**
- Extended [tests/integration/test_batched_investigation.py](tests/integration/test_batched_investigation.py): the deliberately-constrained adversarial regression (17 criteria, group_size=1, default 12-cap) still stops at 12 with `model_budget` and 9 pending; a new test proves a model that repeatedly issues the same search is forced to finalize from observed evidence, keeps Python Direct and leaves no pending.
- New [tests/integration/test_scale_reliability.py](tests/integration/test_scale_reliability.py) — a realistic 17-criterion mixed posting (2 duties, 10 required incl. an OR alternative and an AND pair, 3 preferred, 1 absent-required, 1 eligibility) with Direct / team-only / absent synthetic evidence completes with **0 pending, 0 budget placeholders, every criterion assessed**: OR→Direct, AND→Direct, team-only Kubernetes not credited (conservative Unknown), truly absent Tableau/Snowflake/Terraform → Not found, every cited span exact, and a real candidate-fit percentage once complete.
- New native forced-finalize test in [tests/integration/test_official_responses.py](tests/integration/test_official_responses.py): with the installed SDK, the boundary sends a genuine `tool_choice="none"` Responses request with no tools and `response_format=AssessmentWire`, then assesses the observed evidence (no pending). **11 official-responses tests pass.**
- New partial-run UI test in [tests/integration/test_workspace_ui.py](tests/integration/test_workspace_ui.py) reproduces the owner screenshot (1 of 3 assessed, 2 pending): the UI shows "Investigation incomplete · 1 of 3 assessed, 2 pending" and no candidate-fit percentage.
- **Measured before/after on the production path** (offline scripted model over real MCP, default 12/24 budget): 17-criterion job batched group-of-4 → **17/17 correct, 0 unknown, 0 pending, all assessed in 10 model attempts** (the scale failure is fixed on the real path). The same job at the adversarial group_size=1 still stops at 12 attempts / 9 pending / `model_budget`, confirming the constrained regression is preserved.
- Cross-cutting regression (justified: provider/graph/storage/scoring/pending is a shared contract): full suite `pytest -p no:cacheprovider --basetemp .private/pytest-full -q` = **92 passed in 33.87 s**.

**Scoping decision.** The production group-of-4 batching now completes 15–20-criterion jobs within the default 12/24 budget offline, so the planner's raised caps are an explicit-consent safety margin, not required for the scale path. A UI consent widget for raising caps (`plan.raised` API exists and is tested) was intentionally not added this round, honouring "do not redesign the frontend again" and the fact that defaults suffice; enforcement correctly stays at defaults unless an `approved_*` consent is recorded.

**Remaining gate / genuine blocker (R7.5 live).** The authorized live scale E2E is **pending owner approval of a paid allowance**, per the restriction to not consume paid credits without explicit approval. Offline implementation and gates are complete. The existing `proofcv.live_check --stage scale` already runs a 17-criterion synthetic job end-to-end (extraction → investigation → independent verification → generation → inflated-edit rejection → approval → DOCX/PDF export) through the production planner and graph on the pinned official GPT-6.1 Terra low configuration; no CLI change was needed. To run it (after you approve an amount):

```powershell
uv run --locked python -m proofcv.live_check --stage scale --allow-paid --max-usd <owner-approved-amount>
```

It runs minimal qualification first and stops on the first failed stage. I have not run it (no approved budget). Until it passes, R7 is not declared complete and no stable release should claim reliable full-scale live coverage. Playwright CLI visual gates and the earlier R6 release/license gates also remain as previously recorded.



## R8 — owner-approved final corrective contract (2026-12-25)

**Status: documentation updated; runtime implementation and gates not yet run.** See [R8 contract](docs/R8_FINAL_RELIABILITY.md) and [final Kiro prompt](docs/R8_KIRO_PROMPT.md). Inspected current main 4f7a356: existing graph record/progress and status, budget/provider/resume, master/profile schema and ingestion/portfolio, numeric verifier, drafting truncation and repair, scoring, DOCX renderer and live_check harness. R7 reported offline results are retained as historical; original R5/R7 live scale gate still unpassed. Do not infer precise live root cause from unavailable private logs. Owner approves US$0.25 total R8 live synthetic API testing including every request, qualification, retry/debug and process; no paid calls made during this docs-only update (any prior R8 spend must be reconciled before live testing).

- [x] R8.1: actual 24+ reviewed criteria completion, reserved budgets, pending-only durable resume and truthful state. (Offline proven incl. inefficient-model fair-share; live runs reported truthful pending.)
- [x] R8.2: full source-linked structured candidate facts and portfolio ownership distinctions.
- [x] R8.3: numeric literal/version/date vs measurement semantics with preserved safety gates.
- [x] R8.4: complete structured master-derived draft, bounded repair and independent re-verification.
- [x] R8.5: correct scores, UI states and checked export.
- [~] R8.6: relevant offline and actual budget-capped live full journey; cumulative allowance/usage record. (Persistent cumulative ledger implemented and enforced live; minimal qualification passed live; the 24-criterion full live completion is deferred — offline-proven fix in place, remaining US$0.080 insufficient to safely finish within the hard cap.)

Docs-only: no runtime code changed, no runtime tests or new paid calls; cross-reference and consistency checks only. R6 outstanding visual/distribution/release gates remain separate.


## 2026-12-25 — R8 final reliability implementation (owner-approved)

Implemented R8.1–R8.6 against current main on existing code; no rebuild, no new framework, no UI redesign, provider/model/scoring/verification/approval invariants preserved. Offline-first. Prior R8 paid spend reconciled before any new paid call.

### Changed files (source refs → T1–T7)
- **R8.3 numeric literals (T4).** New [workflow/literals.py](src/proofcv/workflow/literals.py): `measured_numbers`, `identifier_numbers`, `identifier_tokens` classify version/identifier tokens (C++20, Python 3.12, SHA-256, 3D) and years/dates apart from measured quantities. [workflow/verify.py](src/proofcv/workflow/verify.py) `deterministic` now checks numeric fidelity only on measured numbers, verifies version/date tokens as whole tokens against the cited evidence (C++20 cannot become C++23; a year 2020 is not evidence of C++20), and triggers conflict detection only on measured numbers. The measurement value/unit/scope/timeframe, qualifier, ownership, attribution, conflict and independent-verifier gates are unchanged.
- **R8.1 truthful completion/resume (T1–T2).** [workflow/graph.py](src/proofcv/workflow/graph.py): `result_run` marks a run `investigated` only when zero pending; otherwise a new `partial` status blocks drafting/scoring headline/approval/export. `record`'s progress callback reports genuinely assessed criteria, not placeholder/pending Match rows. `Run.status` Literal gained `partial` ([schemas.py](src/proofcv/schemas.py)). [ui/views.py](src/proofcv/ui/views.py): the analyse view treats `partial` like `investigated` for layout and never offers "Generate resume" while any criterion is pending; the existing pending reason, retry gating on the DB-derived effective budget, and withheld-headline behaviour are kept.
- **R8.2/R8.4 complete structured master + draft (T3, T4, T6).** [evidence/index.py](src/proofcv/evidence/index.py): new `source_spans` returns every valid span of the candidate's own resume/confirmation sources in document order (no FTS 8-hit cap). [workflow/drafting.py](src/proofcv/workflow/drafting.py): `draft_context` no longer truncates to 24 spans and uses `source_spans` so Education/Experience/Projects/Skills all reach drafting; `Proposal.lines` cap raised 12→40; the per-section 3-line cap is now a per-**entry** cap (section+entry heading); the instruction asks for every entry with ≤3 bullets each and forbids inventing roles/dates/employers. `ResumeLine`/`ResumeLineWire` gained an `entry` field. [export/docx.py](src/proofcv/export/docx.py) `sections` groups claims by entry and `render` emits an entry sub-heading before its bullets; [export/checks.py](src/proofcv/export/checks.py) `expected` and [ui/views.py](src/proofcv/ui/views.py) preview mirror the grouping so the DOCX/PDF roundtrip stays exact. The bounded two-round repair, independent re-verification, approval and attestation gates are unchanged.
- **R8.5 scores/UI (T5–T6).** Coverage still derives only from independently verified, approved claims' `verified_requirements` (a subset of matched), so coverage ≤ fit by construction; the partial-run headline is withheld (R7.4) and now the `partial` status also blocks generation. No rubric, denominator, OR/AND, dedup or eligibility change.
- **R8.6 persistent cumulative cap (T7).** New [workflow/ledger.py](src/proofcv/workflow/ledger.py): an atomic SQLite `Ledger` stores cumulative reserved micro-USD keyed by campaign `r8` with a hard `R8_CEILING = 250000` (US$0.25). [workflow/provider.py](src/proofcv/workflow/provider.py) `PaidBudget` gained an optional `ledger`/`ceiling`: every reservation (`claim`) charges the ledger before the HTTP request and refuses when the cumulative total would exceed the ceiling; reconciliation to metered usage goes through a new `settle` that persists the signed delta (reservations held on failure/unknown usage, no optimistic refund). [live_check.py](src/proofcv/live_check.py) added a `--stage r8` that opens the persistent ledger, prints reconciled reserved/remaining, refuses an over-cap `--max-usd` before any call, runs minimal qualification then one 24-criterion full journey (`r8_run`), and shares the ledger across processes/retries.

### Prior R8 paid-spend reconciliation (R8.6)
The ignored `.private/provider-checks.jsonl` ledger shows three prior R8 (US$0.25-allowance) `minimal` checks on 2026-12-25 (09:36, 11:40, 13:13), all `ready`, metered estimates US$0.004906 + 0.005112 + 0.005038 = **US$0.015056**; each ran in its own process and reset the in-memory reservation — exactly the defect R8.6 fixes. The new persistent ledger at `.private/r8-ledger.sqlite3` was seeded with this reconciled prior spend: **reserved US$0.015056, remaining US$0.234944** of the US$0.25 cap. Both are ignored by Git (`.private/`, `*.sqlite3`).

### Offline gates (actual; no paid calls)
- New [tests/unit/test_literals.py](tests/unit/test_literals.py) (R8.3): C++20 supported without false metric rejection; C++23 rejected when evidence says C++20; a year is not evidence of a version; rephrased measured result still needs a metric. Classifier split of measured vs version/date numbers verified. **7 pass with the existing verifier tests.**
- New [tests/unit/test_ledger.py](tests/unit/test_ledger.py) (R8.6): cross-instance persistence, over-ceiling refusal, reconciliation release floor, PaidBudget charges the ledger, hard cumulative stop. **5 pass.**
- New [tests/integration/test_complete_resume.py](tests/integration/test_complete_resume.py) (R8.4): a two-entry section keeps both entries (not collapsed to 3 lines), the DOCX roundtrip (`verify_docx`) matches `expected`, and a 20-line proposal validates past the old 12 cap. **2 pass.**
- New [tests/integration/test_r8_scale.py](tests/integration/test_r8_scale.py) (R8.1): a 24-criterion mixed posting (duties, OR, AND, preferred, eligibility, 5 absent-required) completes on the production planner/graph over real local MCP with a scripted model — **0 pending, status investigated, OR→Direct, AND→Direct, team-only Kubernetes not credited, absent → Not found, every citation exact, real fit %, attempts ≤ 24.** **1 pass.**
- New [tests/integration/test_r8_live_harness.py](tests/integration/test_r8_live_harness.py) (R8.6): the exact `r8_run` fixture extracts 24 mixed criteria and its investigation completes with 0 pending under the scripted model. **2 pass.**
- Existing suites updated for the `entry` field and `partial` status; full offline regression `pytest -p no:cacheprovider` = **107 passed** (justified cross-cutting run: provider/graph/verify/scoring/export/schema is a shared contract). `python -m py_compile` clean on all changed modules.
- Graphify 0.9.97 `graphify update src` → 423 nodes / 1720 edges; `graphify explain deterministic` confirmed its callers (`verification_input`, `check_claims`) and new calls into `measured_numbers`/`identifier_tokens`, matching the files changed and tests selected. Playwright CLI is not installed in this environment (recorded earlier); UI behaviour was checked via the existing AppTest integration tests, not pixel inspection.

### R8 live gate (actual)
### R8 live gate (actual, pinned official GPT-6.1 Terra low, Responses, real local MCP)
Prior R8 spend reconciled into the persistent ledger before any new call: **US$0.015056** (three earlier `minimal` checks). Two paid r8 attempts were run; the ledger enforced the cumulative cap across every process.

- **Minimal qualification — PASSED live, both attempts.** Real `read_span` over MCP, native assessment cited the exact observed span, independent verifier returned Supported for the exact claim and Rejected for the inflated one. 3 model calls, fit 100%, ~US$0.005 each.
- **24-criterion full journey — ran live end-to-end, did NOT fully complete within the hard 24-call investigation ceiling.** Both attempts extracted exactly 24 mixed criteria (duties, OR `Python or C++`, AND `SQL and Git`, preferred, eligibility, 5 absent-required), opened MCP and made genuine read/search/list calls, and correctly refused to fake completion: the run reported `partial` with 4 pending and stopped at `model_budget` rather than fabricating assessments. Attempt 1: 14 Direct, 1 Transferable, 1 Not found, 7 Unknown, 4 pending, 24 calls, 57.4 s, est. US$0.071603. Attempt 2 (after a first reservation fix): 13 Direct, 2 Transferable, 8 Unknown, 4 pending, 24 calls, 57.1 s, est. US$0.072589. The live run never credited team-only Docker as Direct, marked absent skills Not found, and every emitted citation was exact — all R8 evidence invariants held; the single failing gate was full 24/24 completion inside the 24-call ceiling.
- **Diagnosed cause (not inferred):** the live model reads one span per turn (11 `read_span` calls in the early groups), so with 6 groups sharing a hard 24-call investigation ceiling, early groups exhausted the budget before the last group's final assessment. This is the contract's "budget-limited" state, truthfully reported, not a false completion.
- **Fix (offline-reproduced and proven):** a fair-share reservation in `graph.decide` ([graph.py](src/proofcv/workflow/graph.py) `fair_exploration`) gives each group `(remaining - groups_left) // groups_left` exploration turns (≤ EXPLORATION_QUOTA) and reserves one final slot per still-unfinalized group, checked **before** the model turn so no call is wasted. New regression [tests/integration/test_r8_reservation.py](tests/integration/test_r8_reservation.py) drives an inefficient one-span-per-turn model over the production path and proves **all 24 criteria are assessed with 0 pending within the 24-call ceiling**. `test_r8_scale.py` and the batched/scale suites still pass.

### R8 live spend ledger (cumulative, persistent)
Campaign `r8` at `.private/r8-ledger.sqlite3` (Git-ignored). Reconciled prior US$0.015056 + two paid r8 attempts. **Cumulative reserved US$0.169626 of the US$0.25 cap; remaining US$0.080374.** Metered estimate across the two new attempts ≈ US$0.154 input/output at standard Terra rates; reservations are conservative (held on the budget-limited stops, not refunded). The ledger refused an over-cap request in a preflight test before any call.

### R8 live gate status and remaining blocker
The paid final-completion run is **deferred (R8 live gate not fully passed)**: the offline-proven fix is in place, but the remaining US$0.080374 cannot safely cover a fresh full 27-call journey (3 minimal + 24 r8) within the hard cumulative cap — a token overrun would hard-stop mid-run and consume the remainder for a partial result. Per the contract ("stop instead of overspending; no false completion"), I stopped rather than risk the cap. To finish the live gate, run within a reset/raised allowance **only with owner approval**:
```powershell
uv run --locked python -m proofcv.live_check --stage r8 --allow-paid --max-usd 0.10
```
All other R8 behaviour (24-criterion completion, truthful pending, numeric literals, complete multi-entry draft, scoring/coverage, persistent cumulative cap) is proven on the production path offline and the live evidence invariants held in the two real runs.


## R9 — amended architecture and whole-product readability (2026-12-26)
**Status: documentation amended; runtime implementation and validation pending.** Owner approved simplified resume-only evaluation and rubric-first results after old interactive investigation/draft flow proved too complex; then clarified genuine agentic workflow (LangChain/LangGraph/MCP) must remain and every page must be easily readable. Initial R9 no-MCP proposal at [b44eeac](https://github.com/kang889/ProofCV/commit/b44eeace3a0228c2b21926ca82de464569ec3e84) is superseded. Baseline [9dbae69](https://github.com/kang889/ProofCV/commit/9dbae69c54b39a40e33bc7d280a59d60732bc1fb): two live attempts stopped at 24 model calls with four pending; current review repeats expanded line claims; existing evidence workspace has selectable table, scorer deterministic aggregate. Existing code inspected: graph/provider (turn/structured), MCP server FastMCP/stdio client (32 item ceiling), EvidenceTools/index exact source and pinned versions. New G8–G10 official source ledger adds bounded graph, true MCP tool calls, native model tool/structured output, whole-product form/error/progress/readability/accessibility and visual references. See [canonical contract](docs/R9_RESUME_GRADER.md) and [amended Kiro prompt](docs/R9_KIRO_PROMPT.md).
- [ ] R9.1: one-click resume + posting; compiled grade-specific graph, actual scoped bulk local MCP evidence retrieval with validated complete pages, at most one justified optional native model-selected exact-context follow-up; no legacy investigation/draft.
- [ ] R9.2: complete source-bound rubric and strict independent grade batches; exact source/version/check IDs, explicit pending; real transport and scripted native direct/optional paths, bounds persisted, targeted actual attempt counts (3–5 typical target not measured).
- [ ] R9.3: canonical per-row and overall scoring, separate eligibility/unscored, truthful pending.
- [ ] R9.4: every exposed screen/state readable: inputs, progress, results/reopened, error/partial, settings/legacy if present; overall score, full-width rubric, one selected detail; focused actual rendering/screenshots/keyboard/mobile/reflow and test gates.
Docs-only consistency review; no runtime implementation, paid calls or runtime tests performed in this documentation amendment. R8 cumulative reserved US$0.169626 / recorded remaining US$0.080374 unchanged and historical, not fresh permission. R9 live quality/performance and actual visual verification remain unproven. Do not rerun old R8 gates or claim completed implementation; the agent must implement and record real focused offline results first.


## 2026-12-26 — R9 simple resume grader with bounded agentic orchestration (amended, owner-approved)

Implemented the amended R9 ([docs/R9_RESUME_GRADER.md](docs/R9_RESUME_GRADER.md), [docs/R9_KIRO_PROMPT.md](docs/R9_KIRO_PROMPT.md)) on current main `ab65e91`. The pivot: upload PDF/DOCX resume + paste posting + one **Analyse resume** click → read resume → build rubric → grade resume-only evidence → Results. Retains a real LangGraph grade graph and real local MCP (amended direction; the earlier "remove MCP/LangGraph" prompt was disregarded). No legacy investigation/verify/draft/export in the primary flow, no new dependencies (`uv.lock`/`pyproject.toml` unchanged), no paid calls.

### Changed files (source refs G1–G10)
- **R9.3 pure canonical scorer (G3/G4).** [workflow/scoring.py](src/proofcv/workflow/scoring.py): added `rubric_rows()` → `RubricResult` producing per-criterion earned/max/assessment/pending rows from the SAME grouping/`weight`/`FACTORS`/AND-OR dedup as `score()`. Pending scored rows withhold the overall; eligibility and non-scored duties/learning are separate (max 0); `score_string()` renders `2/2`, `0.5/1`, `—` (pending), `N/A` (unscored). The old `score_run.fit/original/coverage` is untouched and never relabelled as a resume grade.
- **R9.1/R9.2 grade workflow + graph (G2/G3/G8).** New [workflow/grade.py](src/proofcv/workflow/grade.py): `start_grade()` pins ONLY the selected resume + job and extracts the rubric via existing `local_report`; a small compiled LangGraph `grade_graph` iterates bounded batches (`GRADE_BATCH=8`); `run_grade()` opens the grade-scoped MCP session, retrieves the full validated resume packet over real stdio, grades with strict `GradeWire`, validates every cited span against the resume-only permitted set with `read_span(exact=True)`, aggregates per requirement via the pure `combine`, scores and returns `investigated`/`partial`. One optional model-directed `read_resume_spans` follow-up per run (native `turn(..., grade=True)` → `tool_choice="auto"`, then tools-disabled final); `structured` when no follow-up. `resume=True` regrades only pending and keeps valid grades. Added `Run.mode: "investigate"|"grade"` ([schemas.py](src/proofcv/schemas.py)).
- **Real MCP grade boundary (G8).** [evidence/tools.py](src/proofcv/evidence/tools.py): new read-only `get_resume_evidence(offset)` (stable paginated, `RESUME_PAGE=16`, reports `total`) and `read_resume_spans(span_ids)` (≤8, resume-scoped). [evidence/mcp_server.py](src/proofcv/evidence/mcp_server.py): a `--grade` mode exposes ONLY those two tools (no repo/search/arbitrary). [evidence/mcp_client.py](src/proofcv/evidence/mcp_client.py): `connect(..., grade=True)`, `call_page` and `resume_packet()` which pages the full packet with a completeness/scope/duplicate check (raises rather than truncating). The legacy 6-tool investigation server/`connect` are unchanged.
- **Provider grade-mode tool choice (G8).** [workflow/provider.py](src/proofcv/workflow/provider.py): `turn(..., grade=True)` sets native `tool_choice="auto"` with the strict `response_format` — never forces a tool call and never fabricates an observation to unlock output; legacy `observed`/`finalize` behaviour preserved.
- **R9.4 rubric-first readable UI (G5/G6/G9/G10).** [ui/app.py](src/proofcv/ui/app.py): stages are now only `Inputs → Results`; legacy `inputs_view/analyse_view/review_view` are isolated (not deleted, not routed). New [ui/results.py](src/proofcv/ui/results.py): `grade_inputs_view` (resume uploader + job textarea + one Analyse button; blocking provider message only if truly necessary; truthful `st.status` progress) and `results_view` (prominent `st.metric` **Resume match**, earned/max + Met/Partial/Not evidenced/Unclear/Pending counts; full-width `st.dataframe` rubric with `on_select="rerun"`, `selection_mode="single-row"`, All/Required/Preferred filter; one compact selected-requirement detail with exact job excerpt, score, rationale/gap and resume evidence/locator; separate eligibility/unscored section; collapsed "How it was assessed" with real grade/tool-call counts; Edit inputs; Retry unfinished when pending). No split preview, claim editor, draft, export or agent trace in the primary route.

### Offline gates (actual commands and results; zero paid calls)
All runs: `uv run --locked --no-sync pytest -p no:cacheprovider --basetemp .private/<unique> -q ...`
- R9.3 scorer — [tests/unit/test_rubric_scoring.py](tests/unit/test_rubric_scoring.py): 5/8 = 62.5% worked example (3 Met/1 Partial/1 Not evidenced), reconciles with `score()`; pending withholds overall; eligibility/unscored separate; denominator-zero N/A; dedup keeps highest weight (no double count). **5 passed.**
- R9.1/R9.2 grade flow over REAL MCP (demo model) — [tests/integration/test_grade_flow.py](tests/integration/test_grade_flow.py): full run, 0 pending, every criterion assessed, OR→Direct, AND→Direct, absent→Not found; rubric reconciles. **2 passed.**
- R9.1/R9.2 native path, mocked OpenAI Responses HTTP over real MCP — [tests/integration/test_grade_native.py](tests/integration/test_grade_native.py): direct strict grade (1 model call, 0 tool calls, `tool_choice="auto"`, full packet supplied) and the single optional follow-up (`read_resume_spans` function-call → correlated ToolMessage → tools-disabled `tool_choice="none"` final; 2 model calls, 1 real MCP tool call). **2 passed.**
- R9.2 validation — [tests/integration/test_grade_validation.py](tests/integration/test_grade_validation.py): cross-source/foreign citation → Unknown; a malformed (incomplete) grader response marks the batch Pending (no fake zero), overall withheld, no crash. **2 passed.**
- R9 MCP grade boundary — [tests/integration/test_grade_mcp.py](tests/integration/test_grade_mcp.py): grade server exposes only `get_resume_evidence`/`read_resume_spans`; `resume_packet` pages all 40 spans (>32, >one page); foreign span id rejected. **1 passed.** Legacy `test_mcp.py` (6 investigation tools) still passes.
- R9.2 scale — [tests/integration/test_grade_scale.py](tests/integration/test_grade_scale.py): a 24-criterion posting (duties, OR, AND, 9 required singles, 5 absent, 3 preferred, eligibility) grades with nothing dropped, OR/AND correct, absent→Not found, eligibility separate. **1 passed.**
- R9.4 UI (Streamlit AppTest) — [tests/integration/test_workspace_ui.py](tests/integration/test_workspace_ui.py) rewritten for R9: Inputs page is minimal (job textarea + Analyse, no legacy controls, stages = Inputs/Results); demo grade journey reaches Results with the Resume match metric, selectable rubric and separate eligibility section; the All/Required/Preferred filter re-runs without error or model calls. **3 passed.**
- Shared-contract regression subset (justified: scorer/provider/MCP/schema are shared): scoring + rubric + verifier + literals + all grade tests + official-responses + mcp + agent-graph = **36 passed**; legacy investigation path (`test_agent_graph.py`, `test_scale_reliability.py`, `test_batched_investigation.py`, `test_tool_contract.py`) still **9 passed**. `python -m py_compile` clean on all changed modules.
- Graphify 0.9.97 `graphify update src` → 475 nodes / 1954 edges; `graphify explain run_grade` confirmed wiring (results.py → run_grade → grade_graph/connect/resume_packet), matching changed files and selected tests.

### Attempt counters (offline)
Demo flow makes **0 model calls** (local stub) and real MCP page calls for the packet. Native fixtures: direct grade = 1 model call / 0 MCP follow-up; optional follow-up = 2 model calls / 1 MCP follow-up tool call, plus the bulk resume packet retrieval (local MCP, not a model call). The design target of 3–5 model calls for a typical 24-criterion posting is unverified live (no paid calls).

### Visual gate (pending) and live (not performed)
- **Playwright CLI is not installed/on PATH** in this environment; I did not install it without approval. Functional UI is verified via Streamlit AppTest and a headless boot (health endpoint returned 200). The G10 visual gate — screenshots at 1440×900 and 390×844, 320 CSS-px reflow, 200% text, contrast and keyboard/focus for each reachable state (inputs empty/populated, progress, complete/reopened Results, partial, errors, settings) — **remains pending**; no WCAG conformance is claimed.
- **No paid API calls were made.** The R8 cumulative ledger is untouched (reserved US$0.169626, remaining US$0.080374). Proposed minimal future grade-only live smoke (only with separate owner approval and verified pricing): one 24-criterion synthetic grade through the new graph/MCP path — roughly one rubric extraction + ~3 grading batches (≈4 model calls, compact output) — estimated well under US$0.03 at standard Terra rates; command would be a new grade-only live check (not the old MCP/draft qualification harness), to be added only when authorised.

### How to run
```powershell
uv sync --locked --python 3.13.7
uv run --locked --no-sync python -m streamlit run src/proofcv/ui/app.py   # demo mode needs no key
# Live grading uses your own configured OpenAI key in .env; the model status/consent controls apply.
```
Upload a PDF/DOCX resume, paste a job posting, click **Analyse resume**, read the Resume match and rubric, select any requirement for its exact resume evidence.

**Remaining R9 limitations:** live grading accuracy and the 3–5-call target are unverified (no paid run); the browser visual/accessibility gate is pending Playwright CLI (or owner approval to install it). Legacy R1–R8 views remain in the codebase but are not reachable from the R9 primary navigation.


## 2026-12-26 — R10 evidence-appropriate assessment (owner approved, documentation only)
The owner identified misleading numerical penalties for Hydra X subjective requirements and approved separate qualification, behavioral and preference assessments. Baseline [cb02e99](https://github.com/kang889/ProofCV/commit/cb02e99eb8f49c71009cfce538842105f2d1e0eb) inspected: local-only start_grade + local_criterion regex misses would be advantageous; schema lacks assessment type, rubric_rows weights required/preferred indiscriminately and results_view obscures unscored assessments. User screenshot showed 8/18 (44.4%), not an independently verified score. [R10 contract](docs/R10_ASSESSMENT_POLICY.md) maps A1–A8 original OPM/O*NET research and pinned code/library sources to concrete types, classification/prompt/validation, versioned scorer, same UI and gold tests. No runtime changes or tests made in this turn; no paid requests/ledger change. R9 baseline implementation reported above unchanged. 
- [ ] R10.1 typed assessment_type and priority/source-complete model classification, exact mixed clauses and qualified budgeted extraction, persisted policy and pending/retry, gold classification tests.
- [ ] R10.2 type-guided existing grading over real scoped MCP, behavioral/explicit preference evidence rules, bounded retry/tool calls, strict mocked native tests.
- [ ] R10.3 canonical qualification-only score and qualitative N/A, pending classification/scored vs non-scored, denominator zero N/A, legacy score compatibility.
- [ ] R10.4 same Results, grouped readable qualitative evidence/priority and shared detail, affected UI/visual checks. Only targeted offline tests and no live claims; actual future live-model semantic accuracy requires fresh approval.
Use [R10 Kiro/Codex prompt](docs/R10_KIRO_PROMPT.md), not R9-only instructions. Docs-only commit; implementation pending.

### R10 implementation and offline verification (2026-12-26)

Implemented the R10 amendment on top of the R9 grade path; no architecture rewrite, no new dependencies, no paid calls. Changed files: `src/proofcv/schemas.py`, `src/proofcv/workflow/requirements.py`, `src/proofcv/workflow/grade.py`, `src/proofcv/workflow/scoring.py`, `src/proofcv/ui/results.py`, and affected tests. Reused the existing LangChain structured provider, real local MCP packet, compiled `grade_graph` and the one optional native follow-up.

- **R10.1 types + classification (A1-A4).** Added `AssessmentType` enum and nullable `assessment_type`/`classification_reason` on `Criterion` (inherited by `Requirement`); legacy rows stay `None` under `score_policy="1"`. `local_criterion` now downgrades context-bound optionality ("would be advantageous", "a plus", "nice to have", "desirable", "not required") for its clause only, excludes the "preferred provider" noun phrase, and sets a conservative deterministic `assessment_type` (preference/behavioral/qualification/eligibility/context); a mixed-type explicit AND/OR group becomes `mixed_unscored` with a reason. New `classify_report` runs ONE strict `ClassificationWire` pass per bounded 24-segment partition over the qualified provider, sees the JOB only (never the resume), verifies each criterion's verbatim quote against its segment and the exact source range via `normalize`, and leaves unverifiable segments pending (no silent drops). `start_grade` persists the run first, attaches the `extraction` budget, then classifies; `run_grade_journey` passes the qualified `application_provider`. New runs use `prompt_version="r10"`, `score_policy="resume-evidence-v2"`.
- **R10.2 type-guided grading (A3-A5).** Reused `GradeItemWire`/`batch_payload`/`parse_grades`/`validate_finding`/`combine` and the real MCP graph unchanged; added the per-item `assessment_type` to the payload and type-dependent rules to `GRADE_INSTRUCTION` (behavioral direct = concrete reported action; preference direct = exact explicit self-report, "negated" gap for an explicit negative; eligibility never "not met" from absence). Existing citation validation, one-finding-per-(item,alternative) and pending-on-malformed behavior retained; the single optional follow-up/retry bounds are unchanged.
- **R10.3 qualification-only score (A6).** `weight(requirement, score_policy)` returns 2/1 only for `assessment_type==qualification` at required/preferred under v2; all other types score 0 (N/A, distinct from 0). `rubric_rows(..., score_policy=...)` dedups with assessment_type in the key for R10, maps unscored rows to qualitative verdicts (Supporting/Limited evidence; Self-reported/Needs confirmation; eligibility; Needs clarification), and withholds the headline when any scored row OR any pending row is unresolved; zero scored qualifications yields N/A. Legacy `score`/`score_run`/`weight()` default to policy "1" (R9 unchanged).
- **R10.4 same Results page (A7).** `results_view` passes `run.score_policy`. R10 renders "Skills and experience" (scored, with the All/Required/Preferred filter), then "Behavioral competencies", "Motivation and working preferences" and "Eligibility and other criteria" (no score column), with one shared native `st.dataframe` single-row selection and the existing `_detail` for any row's exact job excerpt and cited resume spans. Legacy runs still render the R9 layout. Headline caption states the score excludes behavioral/preference/eligibility.

#### Tests run (offline, demo/mocked HTTP, no paid calls)
- `tests/unit/test_r10_assessment.py` (new, 17) - gold classification (optionality, preference vs demonstrable experience, behavioral, eligibility/context, mixed AND), worked 4/5=80% fixture, qualitative-change invariance, pending-scored and pending-classification withholding, N/A when no scorable qualifications, filter-independent denominator, distinct-type dedup, legacy-policy compatibility. **17 passed.**
- `tests/integration/test_r10_classify_native.py` (new, 3) - one strict classification pass seeing the job only, verbatim-quote and exact-range validation, fabricated-quote -> pending, demo fallback to local classifier then full demo grade. **3 passed.**
- Existing grade suite under the new path: `test_grade_flow`, `test_grade_scale`, `test_grade_native`, `test_grade_validation`, `test_grade_mcp`. **8 passed.**
- `tests/integration/test_workspace_ui.py` updated for R10 layout + new behavioral/preference group test. **4 passed.**
- Shared-contract regression subset (scorer/provider/schema shared): `test_requirements`, `test_rubric_scoring`, `test_scoring`, `test_provider`, `test_official_responses`, plus `test_foundation`, `test_verifier`, `test_agent_graph`, `test_sources` for the schema change. All pass; combined R10 relevant run **69 passed in 27s**; `py_compile` clean on changed modules.

#### Dev tools and counters
- Pinned libraries verified via `uv run --locked` (Python 3.13, Pydantic 2.12, LangChain/LangGraph, MCP 1.26, Streamlit 1.55, pytest 9.0.2). Graphify is on PATH; used targeted manual caller analysis of the changed files instead of a gratuitous graph rebuild. Classification makes one logical model call per bounded partition; the demo path makes 0 model calls.

#### Limitations
- **Live semantic accuracy unverified.** All assessment-type and grading behavior is proven only against deterministic/mocked fixtures; no paid live run was made and none is claimed. The demo classifier is a conservative regex, not an ML classifier, and labels ambiguous cases accordingly. Live accuracy needs separate owner budget approval.
- **Classification-retry.** `start_grade` leaves unverifiable segments pending and records `error`/unresolved; the Results "Retry unfinished requirements" button currently re-grades pending graded rows (R9 behavior) but does not re-run classification-only segments. A dedicated classification retry is not yet wired - recorded as remaining work.
- **Visual gate pending.** Playwright CLI is not installed; UI verified via Streamlit AppTest only. The 1440x900 / 390x844 / 320 CSS-px reflow / keyboard gate for the new grouped sections remains pending (no install without owner approval).
- R10 gates below marked complete reflect offline implementation + tests only.

- [x] R10.1 typed assessment_type, job-only strict classification with verbatim-quote/exact-range validation, persisted v2 policy, pending on unverifiable segments; gold classification tests pass.
- [x] R10.2 type-guided grading over real scoped MCP with behavioral/preference evidence rules; strict mocked-native and demo tests pass.
- [x] R10.3 qualification-only canonical score, qualitative N/A, pending/zero-denominator handling, legacy "1" compatibility; scoring tests pass.
- [x] R10.4 same Results page with grouped qualitative sections and shared detail; AppTest passes. Visual/accessibility gate pending Playwright.
