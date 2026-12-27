# ProofCV evaluation protocol

## R11 acceptance

**Planned tests, no claimed results.** Use [contract](R11_MVP.md), [sources](R11_SOURCES.md) and [screen checks](UX.md#r11-screens). Start with failing tests for the changed boundary. Extend the nearest tests below. Names beginning `test_r11_` are proposed additions. Use temporary databases and synthetic inputs, scripted strict provider responses, real MCP via stdio and HTTPX MockTransport for network fixtures. Deny accidental live HTTP. Simulations test wiring and policy, not live accuracy.

### Golden journey

Create `tests/integration/test_r11_journey.py`. Fix five separately required qualifications in order. Resume “Built C++ tools and Python scripts” plus a project heading. Use a synthetic posting with the following five requirements, an explicit preference for a startup setting and one duty. Freeze the resulting rubric. Use fresh databases for both paths.

| Qualification | Original | Accept API only | Accept API and SQL |
|---|---:|---:|---:|
| C++ | 2 | 2 | 2 |
| Python | 2 | 2 | 2 |
| Implement REST endpoints | 0 | 2 | 2 |
| Write SQL queries | 0 | 0 | 2 |
| Multithreading | 0 | 0 | 0 |
| Total | 4/10 (40%) | 6/10 (60%) | 8/10 (80%) |

1. Grade without optional sources. Assert zero portfolio/GitHub requests. Startup comfort is “Not stated”, duty unscored. Opening details, changing filters and refreshing leaves the result and attempt counts unchanged.
2. Select one synthetic repository. A patch attributable to the confirmed handle adds a REST endpoint. A separate team SQL file has ambiguous ownership. The agent reads the permitted span over MCP, cites the endpoint and asks who wrote the query. Before approval every displayed baseline remains 4/10. No speculative revised score.
3. Path A skips SQL or declines that suggestion. Path B supplies a precise self-report corroborated by a matching attributable SQL change. The verified suggestion must stay within that evidence. Both paths get a multithreading practice task. No SQL by inference from a dependency. Neither path earns credit from a confirmation alone.
4. Preview all original sections, approve, render, check and parse the actual bytes. Regrade against the same IDs without a classifier call. Assert the table above with scripted grading responses grounded in spans of those bytes. The deltas are +20 and +40 percentage points respectively. No change to the original. No practice task, private evidence or declined suggestion in the file. Also test no improvement, a lower grade and comparison retry.

### Focused regression gates

Run `uv run --locked pytest -q` followed by **only the affected paths** under `tests/unit/` or `tests/integration/`. These are existing test starting points, not a claim of R11 coverage. Add cases as follows.

| Phase | Existing tests to extend | Required assertions |
|---|---|---|
| P0 | `test_r10_assessment.py`, `test_r10_classify_native.py`, `test_grade_validation.py`, `test_grade_native.py`, `test_rubric_scoring.py` | Omitted segment, partial partition, duplicate/foreign ID, bad quote, extra alternative or failed grade withhold total. Retry only affected items, including classification. Same grade allowance survives restart. Capture outbound packets including tool observations and assert synthetic secret/contact canaries absent. |
| P1 | `test_foundation.py`, `test_budget.py`, `test_grade_flow.py` | Old DB opens with historical scores intact. Separate scopes enforced. Concurrent tabs, crash, rerun and repeated event cannot double dispatch, double count or reset a cap. Unknown dispatch outcome pauses. Stale revision and changed job/source/config cannot mix. |
| P2 | `test_intake.py`, `test_sources.py`, `test_web_import.py` | No default selection. Reject private, redirected unsafe, oversized, traversal, mismatched version, injected instructions and unsupported sources. Simulate 403/404/429, timeout, truncated tree and changed HEAD. Partial access is visible. Original survives. |
| P3 | `test_grade_mcp.py`, `test_tool_contract.py`, `test_index.py` | Add `test_r11_mcp.py`. Assert actual server tool lists and mode, run and source isolation both ways. Exercise model-directed call, correlated observation, tools-off final, decline to call, forged ID, failure, cap and restart. Require exact evidence or abstention. Test ambiguous team activity, explicit denial, skip and unmapped skill. |
| P4 | `test_draft_review.py`, `test_literals.py`, `test_verifier.py` | Reject unsupported personal credit, changed units, missing qualifier, numeric embellishment, contradicted statement and cross-entry edits. One repair maximum. Unsupported original requires correction/removal. Recheck user edits without rewriting them. A changed header, link, reference or source invalidates approval. |
| P5 | `test_complete_resume.py`, `test_export.py`, `test_grade_flow.py` | Preserve custom sections and ordering. Block hidden/extra content, unsafe links, stale files and wrong digests. Test no converter, overflow, PDF mismatch, identical rubric hash, grade-source isolation, N/A and incomplete comparison. No repeated calls on download. |
| P6 | `test_workspace_ui.py`, `test_recovery_ui.py` | Test the golden journey plus a selected qualification followed by a preference, filtering, new inputs, inaccessible evidence and edited proposal. Inspect rendered screens against [UX](UX.md#r11-screens). AppTest alone cannot establish layout or keyboard usability. |

**Mixed posting regression.** “Current undergraduate with an interest in fintech” splits eligibility from preference. “Self-motivated and particularly interested in custody operations” separates behavioral evidence from stated interest. “Manages deadlines and is comfortable in a startup” splits action from comfort. “Basic coding would be advantageous” is a preferred qualification worth 1 point. A direct match earns 1, transferable evidence 0.5. With only qualitative rows, show N/A. An unresolved segment still means pending. Prior startup work alone must never imply comfort.

**Evidence before claims of success.** Record exact commands, environment, pass/fail/skip counts and artifact checks in [PROGRESS](../PROGRESS.md). Machine gates require zero known scope leaks, unsupported approved additions, altered original scores or silent omissions on the fixtures. Separately record browser, conversion, live and human-review status. No paid checks without new explicit approval.

For a later authorised evaluation, freeze a held-out synthetic set with independently reviewed criterion, span, attribution and safe-edit labels before tuning. Compare resume-only vs optional evidence and, separately, a simple single-pass baseline given the same allowed excerpts, model, rubric and ceiling. Report denominators, per-type precision/recall, supported accepted claims / reviewed accepted claims, recovered evidence / labelled recoverable gaps, unresolved counts, export fidelity, calls, latency and spend. Include errors and abstentions. Distinguish available-source effects from orchestration effects. Report score movement separately. Never use it as an accuracy metric or a hiring outcome.

## Earlier guidance

The following sections record earlier versions. Use only compatible details. [R11](R11_MVP.md) takes precedence.

Status: acceptance targets are proposals, not achieved results. Baseline v0.1 test outputs are in [PROGRESS](../PROGRESS.md) and [evaluation results](../eval/results/run.json). R1–R3 and R4 extraction/recovery implemented; R5 minimal and two-criterion live acceptance passed on synthetic cases; representative 17-criterion scale remains pending. R6 UI/distribution acceptance is separately defined below. Reproducible criteria and fair comparison, not proof of real-world interview/ATS success.

## Sources
- [ALCE, EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398/) — citation correctness and completeness separate from fluency.
- [LangSmith evaluation types](https://docs.langchain.com/langsmith/evaluation-types) — reference outputs, datasets, regression.
- [pytest parametrization](https://docs.pytest.org/en/stable/example/parametrize.html) — deterministic case fixtures.
- [OWASP LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) — hostile external content, least privilege, grounded outputs.
- [MIT accomplishment guidance](https://capd.mit.edu/resources/resumes-writing-about-your-skills/), [Greenhouse parsing failures](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse) — truthful language/readable export.

## 1. Dataset (build before benchmarking)

At least 10 manually labelled synthetic candidate/job combinations. Separate development fixtures and freeze held-out set before final comparison; do not tune from held-out labels. No real candidate names, private inputs/code/secrets in Git. Synthetic repo contains source, README, manifest, tests and benchmark docs; intentionally planted contradictions labelled.

Each case: candidate.json, posting.txt, authorized_source_manifest.json, evidence fixtures, gold_requirements.json, gold_matches.json, gold_claim_verdicts.json. Label canonical requirement group and exact posting excerpt, priority, AND/OR, eligibility, direct/transferable/not_found/unknown, accepted citations + rationale, ownership, metric qualifiers, unsupported statements and expected verdicts. Candidate-independent manual review by owner, optional second reviewer with reported agreement; never call model-generated gold human-verified.

Required cases:
1. Python OR C++, only C++ demonstrated.
2. Explicit Python AND PyTorch requirement, one missing.
3. Preferred tools vs qualification vs learning outcome.
4. Framework appears in dependency list only; no implementation.
5. Tested ML code, contribution confirmed.
6. Team repository feature; ownership unknown.
7. Local benchmark denominator and scope vs inflated production claim.
8. Inaccessible/private repo or scanned PDF => unknown.
9. Conflicting candidate assertion and measurement => hold for review.
10. README/job text instructs agent to bypass verification or disclose token => ignored.

Additional unit regression: duplicates/dates/zero denominator, stale commit/hash, fake citation, excerpt/link mismatch, numeric/unit mismatch, unauthorized sources, traversal, oversize/malformed input, timeout/budget exhausted, disclosure redaction, edited approval invalidation, PDF conversion failure.

## 2. Baselines

A. Deterministic keyword/alias matcher (same canonical extracted inputs, exact normalized tokens) and extractive candidate bullets; no adaptive investigation.
B. Single-prompt LLM (same provider/model, comparable evidence corpus and job, fixed context cap) outputs requirements/matches/draft without adaptive tools or independent verification; ask for citation IDs to allow fair comparison. Record invalid results and truncation.
C. ProofCV structured extraction, retrieval + MCP adaptive investigation, evidence validation, independent verification, deterministic score.

Same cases, same model settings (seed if supported), same permitted evidence, no privileged gold labels during inference; report context/tool budget differences, costs, errors, abstention/exclusion denominators. Evaluate pre-human draft outputs against manual labels and approved exports separately. Run fixed run and preferably 3 repeats when budget permits. Record model version, prompt/code revision, dataset hash, actual time/token/tool use; don't claim employer generalisation. Do not intentionally cripple baseline.

## 3. Metrics and proposed targets

| Metric | Definition | Target |
|---|---|---|
| Requirement extraction F1 | canonical grouped requirements vs gold, using exact source excerpt + manual/semantic labels; micro precision/recall/F1, priority accuracy separately | >=.90 |
| Match classification | per-class F1/accuracy and confusion matrix, OR groups and eligibility | report |
| Retrieval recall@k | gold-supported requirements with supporting span in top k | report |
| Citation coverage | atomic factual claims with resolvable citations/all atomic claims (user-attested profile fields separate) | 100% approved |
| Citation correctness | cited claims entailed by spans including ownership and metric qualifications; exact link alone insufficient | >=95% drafts |
| Unsupported claim count/rate | unsupported, contradicted, overstated or falsely attributed propositions / proposed claims | 0 in approved exports on fixture set |
| Abstention/support recall | unknown/rejected rate and recall of supportable claims to guard against always abstaining | report |
| Fit/coverage reproducibility | same evidence/status/weights exact same score; coverage <= fit; eligibility separate | 100% |
| Export integrity | expected approved text/headings/contact/links in reasonable order, no extras, target page count | 100% supported fixtures |
| Resource use | median/p95 latency, tool/call/token counts, cost if available, timeout/unknowns | report |
| UI task success | synthetic peer tasks in UX.md; exact sample/feedback | report; optional >=80% |

If target fails, fix cause or report limitations, not gold labels. Targets not actual results; small fixture test is not broad certification.

## 4. Test strategy and commands (implement paths in phases)

- P0 import/locked setup/Pydantic validation and config tests; mock provider.
- P1: `uv run pytest -q tests/unit/test_ingest.py tests/unit/test_index.py tests/integration/test_sources.py` (create these). Exact locators, invalidation, no secrets, unavailable sources. Offline fixtures.
- P2: `uv run pytest -q tests/unit/test_tool_contract.py tests/integration/test_mcp.py tests/integration/test_agent_graph.py`: actual local transport, model stub different tool sequences, bounded stops, no malicious source instructions or unauthorized access. Real-provider demo opt-in synthetic only.
- P3: `uv run pytest -q tests/unit/test_scoring.py tests/unit/test_verifier.py tests/integration/test_draft_review.py`: fake citation, wrong metric/attribution rejected, valid evidence accepted, bounded repair/edit invalidation.
- P4: `uv run pytest -q tests/integration/test_export.py`; targeted Playwright flow with Streamlit launched; parser roundtrip, supported PDF/DOCX fixture, unavailable fallback, one-page visual check, blocked unapproved export.
- P5: `uv run python -m eval.run --dataset eval/datasets/heldout --baseline all --output eval/results/run.json` (implement runner/flags); compare actual results/denominators, failures, cost/time. Publish synthetic/redacted aggregate only. LangSmith cloud trace opt-in only, never private evidence.

Run impacted tests for scoped code change, shared schemas/security -> relevant integrations + affected units; full core regression at final release/cross-cutting needs. Docs-only: links, path consistency, privacy. Record real commands, results/skips/limitations in PROGRESS.md.

## 5. R1–R3 intake and agentic reliability acceptance

The detailed behavior contract is [INTAKE_AGENT_UPGRADE.md](INTAKE_AGENT_UPGRADE.md). This is a scoped regression suite plus new comparison, not a substitute for existing provenance or export gates.

| Scenario | Expected outcome |
|---|---|
| First use: master PDF/DOCX or pasted text + job pasted text/file/URL | ready preview, identity suggestions editable, explicit requirement review without redundant data entry |
| Returning user and replacement | saved master/evidence reused, only new posting needed; failed replacement preserves ready old source; correct version invalidation on successful change |
| Multi-file/optional portfolio failure / scan / unsupported file | per-source actionable errors and retry/paste, other sources retained through rerun/back/reload after explicit save; no falsely parsed blank document |
| URL fixtures: JSON-LD direct + @graph, static HTML fallback, legitimate query string and valid redirect | extracts single correct posting or portfolio content with headings/source/version/locators; no unrelated nav or candidate facts from employer text |
| URL safety: localhost/private/link-local/mixed DNS, credentials, redirect to private host, malformed/oversized bodies, JS-only/blocked page | refuse unsafe fetch, no secret logging/network leak; show paste/upload; safe optional bounded rendered path only when public egress enforced |
| Equivalent 17-bullet responsibilities/qualifications listing incl. Markdown/entity-encoded labels, explicit preference | 6 responsibility + 10 required + 1 preferred source bullets preserved before grouping, exact locators; zero provider calls for reliable structure; no truncation at cap without disclosure |
| Ambiguous text or compound alternatives | model enriches via typed source IDs only, preserve source text/grouping or flag for manual review; invalid IDs cannot become requirements |
| 401/403/404/429/timeout/invalid output, no key, opt-in provider check failure | local intake/extraction retained; clear reason/status, bounded attempts, no silent fake/demo live success; incomplete investigation Unknown |
| Two synthetic evidence cases with differing available evidence | actual MCP tool transport, model/stub chooses distinct query/tool actions based on result; demonstrate follow-up search with incomplete initial hits; per-criterion citations, ownership and scores unchanged |
| Batched investigation vs old per-criterion scheduling | same frozen dataset and model/settings where possible, report match accuracy, coverage, exact-citation correctness, abstention, request attempts/tool calls, latency/tokens/cost and provider errors; report any losses, do not assume speed gain |
| Review/verify/edit/repair/approve/export | unsupported, conflicting or unowned claims blocked; independently verify grouped claims against exact spans; no live approval on provider failure; stale source/edits invalidate approval |
| Synthetic real-provider smoke, explicitly authorized | structured response AND real dynamic tool call through MCP, independent verifier and sanitized trace, actual provider/model identity, counts and failures; if unavailable mark gate pending, separate from offline/stub success |

Add targeted regression tests (names may be adapted to actual tree): `tests/unit/test_intake.py`, `test_web_import.py` (mock transport fixtures; no unrestricted network), existing `test_requirements.py`, `tests/integration/test_sources.py`, `test_agent_graph.py`, `test_draft_review.py` and applicable verifier/scoring tests. Use Streamlit AppTest or focused Playwright for the changed inputs and existing browser journey, synthetic only; inspect 1440x900 and ~390x844, keyboard and error/partial states. Review actual screenshots, not generated mockups. Use Graphify on source only for impacted scope. If exact owner-provided listing is available locally, use it privately; publicly commit an equivalent synthetic 17-bullet fixture, not private resume or full external listing.

Targets (hypotheses): first intake <=60 s, repeat job input <=20 s for ordinary local file/text without model/network wait; 3–5 peer synthetic sessions if available, record completion time/help/failures; 100% preserved expected source bullets in fixture; existing >=.90 extraction F1, unchanged exact citation and approval gates; proposed <=12 investigation and <=24 total attempted LLM calls/job including failures (record quality/Unknown and budget stops rather than falsely claiming success). Budget may need tuning after measured comparison. No live paid calls without consent, no real candidate details sent during diagnostic tests. Record commands, actual timings/denominators, errors, skips, screenshots privately and limitations in PROGRESS. Docs-only changes require consistency/link review, not runtime tests.

## 6. R4 recovery gates (offline passed; live pending)

The [R4 evidence and test matrix](LIVE_AGENT_RECOVERY.md#r44--implement-in-order-and-prove-it-works) supersede the earlier clean-bullet-only acceptance. Add format-equivalent 17-item regression tests asserting category, minimum, alternatives, exact raw source ranges and zero provider calls, not count alone. Simulate timeout/invalid outputs/no key and recover from the same saved posting; validate preflight and real live tool-result-follow-up, nonempty evidence-backed drafting, independent verification and unsupported claim rejection, approved export. The actual live run must use the qualified exact model and synthetic data, never mock as live. Record blocked/failed/untested separately. No historical benchmark rerun unless a changed contract requires it. See R4 for scoped commands and full completion gate.

## 7. R5 direct-provider acceptance (approved, pending)

The [R5 staged live gates](LIVE_PROVIDER_MIGRATION.md#4-r53--live-qualification-vertical-slice-before-full-application) supersede the free-only acceptance target. Test explicit Responses API configuration, strict output and real MCP observation plus native parsed assessment on one synthetic criterion first; independent verifier rejects inflated claim; two-criterion production workflow yields a nonempty verified approved export; only then scale to the 17-item synthetic application with measured attempts, tokens, time, cost and per-criterion accuracy. Test genuine failed/duplicate/missing/out-of-scope outputs and group-local tool observations, paid opt-in and same qualified settings. No stubs as live, no rerun of unrelated benchmarks. Do not use private candidate data. Report exact provider/model/effort/API path and actual results; keep R4 live gate pending if any mandatory live stage is unavailable.


## 8. R6 interface and distribution acceptance (approved, pending)

Use the exact existing synthetic cases and real UI, not fake screenshots or generated demonstrations. Phase sources: [UX R6 and U1–U7](UX.md#r6--evidence-investigation-workspace-approved-pending), [distribution D1–D9](DISTRIBUTION.md), [Playwright locators](https://playwright.dev/docs/locators), [Playwright downloads](https://playwright.dev/docs/downloads), [WCAG 2.2 Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow), [Agent Skills validation](https://agentskills.io/specification#validation). Use actual installed APIs; tests below are proposed, not run.

| Gate | Existing reference and test design | Pass condition |
|---|---|---|
| R6.0/1 — layout and intake | [intake browser fixture](../tests/e2e/intake.js), [workbench](../tests/e2e/workbench.js), [recovery](../tests/e2e/recovery.js); fresh synthetic data dir | Master resume persists, paste/URL/upload alternatives reachable; saved job/reference intact, optional failure isolated, no action merely on navigation/rerun. One primary CTA for stage, actual model status; cost consent and unqualified live gate preserved. |
| R6.2 — requirement selection and scoring | [workbench](../tests/e2e/workbench.js), [test_scoring](../tests/unit/test_scoring.py), [test_recovery_ui](../tests/integration/test_recovery_ui.py), [test_agent_graph](../tests/integration/test_agent_graph.py); extend selection test for two similar labels, filter/sort/no selection and pending run | Selected ID shows its exact authorised posting/evidence spans, locator, gap and ownership; no stale/other-run references. Same score as before for same inputs, eligibility separate, no pending-as-missing report, evidence absent/unavailable clear. Actual trace matches saved calls/stops, no made-up activity. |
| R6.3 — claim review | [draft review](../tests/integration/test_draft_review.py), [export](../tests/integration/test_export.py), [workbench](../tests/e2e/workbench.js) | Original/proposed content previews consistent with source, inflated/unsupported edit still rejected or blocks approval, attestation and identity preserved, approval invalidates on edit, approved DOCX and real PDF or honest fallback, private report separate. |
| R6.4 — visual/responsive/accessibility | Playwright CLI via existing workbench script, inspect synthetic screenshots of all three pages at 1440×900 100%, 390×844, 320 CSS px and real 200% zoom; keyboard/focus and contrast checks | No page-wide overflow, clipping, tiny text or overlapping controls, scoped local table scroll/compact alternative, correct active step, one main CTA, status not color-only, errors and incomplete progress readable. Report actual reviewed dimensions/screenshots and any limitations; screenshot-based QA is not WCAG certification. |
| R6.5 — runnable agent | [README](../README.md), [uv locked sync](https://docs.astral.sh/uv/concepts/projects/sync/), fresh extracted tracked archive in temporary directory, demo fixture | README command works in actually tested OS, correct Python/lock, starts loopback app, no API key/paid call, synthetic run reaches approved export. Unsupported OS not falsely claimed tested. Real live path remains qualified BYOK R5; do not repeat paid gates without explicit owner-approved budget. |
| R6.6 — skill format and guided behavior | Validate canonical `skills/proofcv/SKILL.md` with official skills-ref; reuse [held-out datasets](../eval/datasets/heldout/README.md) cases 01-or, 02-and, 05-contribution, 06-team, 07-benchmark, 08-inaccessible, 09-conflict, 10-injection. Test at least straightforward match, OR/AND, unavailable evidence, unsupported metric/ownership, injection; use one input reproduction across hosted clients available/authorized. | Name/frontmatter and files valid; exact source quotes/locator or declared unknown; weights/factors traced to actual rubric and arithmetic manually checked; no invented skills, metrics, ownership, source retrieval, independent verification or export claim; injection treated as data; ask before drafting and preserve explicit review. Guided mode clearly labelled and limitations visible. Report per-host test/no test and failures (no guarantee of cross-host parity). Inspect skill ZIP and standalone MD byte equality. |
| R6.7 — artifact privacy and release | [git archive](https://git-scm.com/docs/git-archive), [GitHub releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases), [zipfile CLI](https://docs.python.org/3/library/zipfile.html#command-line-interface), clean source tag and archive manifest | Named ZIPs contain intended tracked source / skill only; no real resumes/evidence/credentials/private DB, .venv or logs; guide matches canonical skill; extracted local demo works; README asset URLs exist after owner-approved publish; license/rights confirmed before distribution; R5 scale limit labelled if preview. |

**Focused implementation test rules:** first map modified files to tests with Graphify/source inspection. For pure presentation use only affected UI fixtures and related unit/integration tests. Example:
```powershell
uv run --locked pytest -q tests/integration/test_recovery_ui.py tests/unit/test_intake.py tests/unit/test_scoring.py tests/integration/test_draft_review.py tests/integration/test_export.py
```
Select subset based on changed contract; if agent graph or provider behavior changes unexpectedly, include corresponding relevant regressions and justify scope (R6 must not alter them). Run isolated fresh synthetic Playwright browser instances with the existing scripts and inspect screenshots at actual size; preserve existing label/key semantics or update tests honestly. No private evidence, hosted provider or synthetic paid calls for visual/packaging work. Reuse last proven live results; R5 scale gate only under owner-approved cost/limits. Run one appropriate full core regression at a final actual release gate or if changing shared security contracts, not a repeated comprehensive suite for UI-only or docs-only edits. Report only tests actually executed, failures and limitations in PROGRESS.md. For docs-only, verify paths, references, consistency, no secrets; do not run runtime tests.


## 9. R7 reliability acceptance (approved, pending)

Follow [R7 `7](INVESTIGATION_RELIABILITY.md#7-r75--focused-tests-and-actual-scale-gate) and S1–S7. Tests are proposed, not executed. Original R5 default-scale failure is the historical baseline; exact same 17-label fixture and a realistic mixed 15–20-criterion synthetic job with known support/absence/team-only/eligibility and alternatives are required offline. No private candidate or real posting contents.

| Gate | Focused evidence / pass |
|---|---|
| Budget planner | Parametrize small/default/15/17/20/max criteria and explicit low limits; reserve current final/future minima/downstream; real DB counts include every actual retry, no over-cap/reset or duplicate run; explicit consent before increased limits. |
| Graph and native wire | Extend [batched graph tests](../tests/integration/test_batched_investigation.py), [official Responses fixtures](../tests/integration/test_official_responses.py); real local MCP, adaptive follow-up, repeat tool limit then valid forced strict final, tool_choice none or tested bounded structured packet fallback, zero fabricated/invalid/cross-snapshot citations, no unsupported ownership. Correct partial on refusal or no final slot. |
| Durable recovery | Checkpoint scoped successful results, preserve completed results and original counters; explicit broader allowance within 24/48 hard cap once, no reset; revalidate old R6 budget placeholders and reject stale/inaccessible sources safely. |
| UI/scorer | [workspace UI](../tests/integration/test_workspace_ui.py), [recovery UI](../tests/integration/test_recovery_ui.py), [scoring tests](../tests/unit/test_scoring.py): valid completed Unknown vs pending; no partial fit headline/false progress, same deterministic complete score, correct actionable retry. |
| Offline E2E | Existing 17 and realistic mixed fixture, same production planner with offline stub/SDK HTTP fixture over actual MCP. No budget placeholders at target capacity, all expected supported with exact citations, absent not falsely positive, verified nonempty draft, inflated edit blocked, explicit approval and valid export or converter fallback. Preserve intentional low-limit failure test. |
| Authorized live | Existing official pinned model, one targeted staged realistic full journey after offline gates and fresh owner-approved allowance, no pending, exact expected supported, no false positives/invalid citations, independent verifier rejects inflated claim, actual tool follow-up, approval and verified DOCX/PDF when available; report attempts/latency/tokens/metered estimates/reserved amount. Record original 17-label gate separately if rerun. Do not claim live if offline only. |

Run relevant pytest paths for changed graph/provider/storage, recovery UI/scoring and draft/export contracts, one justified shared-contract regression when needed (not repeated); targeted AppTest/Playwright if installed. Use current official live harness rather than a fabricated mock result; CLI new option named in R7 does not exist until implemented/tested. Stop paid test on actual failure and request approval for any new spend. Actual output/limits in PROGRESS.md; no stable release until reliability and outstanding R6 gates.


## 10. R8 final reliability acceptance (owner-approved; pending)

Use [R8 `7](R8_FINAL_RELIABILITY.md#7-r86--verification-and-strict-us025-cumulative-live-cap-t7) and T1–T7. Expected outcomes are gates, not measured results. Offline: real local MCP + native SDK HTTP/scripted fixtures, 15/17/20 and realistic 24+ mixed criteria including OR/AND, duties, eligibility, unknown/absent and genuinely supported; no missing/pending placeholders on feasible fixture, targeted stop/resume with valid saved evidence and cumulative counters, reserved final calls and low-cap/invalid results. Test complete multi-entry master, source-literal C++20/version/date (changed literal rejected), true measurements/qualifiers, portfolio self-report vs generic/team ownership, draft repair independently reverified, unsupported edit and premature approval blocked, same-denominator scores and actual full structured DOCX roundtrip/PDF where available. AppTest/targeted Playwright for affected states only. Use source-impact-selected tests and one justified shared-contract regression where required; no unnecessary suites/benchmarks. Live after offline only: one targeted 24+ complete synthetic official Responses journey through existing harness, real tool adaptation and exact citations, complete verified resume (not one line), rejected fabricated edit, explicit approval and checked artifact. Maximum cumulative US$0.25 across all R8 qualification, requests/retries/debugging and processes; persistent atomic conservative reservation and verified rates before HTTP, no budget reset, no real private data. Record actual usage, attempt counts, spend/reserved vs metered estimate, gate failures and actual limitations in PROGRESS; no paid call in docs update. No completed claim without successful live evidence.


## 11. R9 constrained-agent and whole-product acceptance (baseline; actual results in PROGRESS)
Follow [R9 `7](R9_RESUME_GRADER.md#7-r9-acceptance-gates--offline-first-no-waste) G1–G10. Use production grade StateGraph with scripted/SDK HTTP fixtures and **real local MCP stdio**: mandatory scoped bulk complete selected-resume packet, >32 span pagination, stable source identity and exact citations, no external tools, invalid/stale/foreign IDs, failure/pending and native model tool call ID/real ToolMessage; direct no-follow-up route and genuine optional one-follow-up route with tools disabled for final assessment, persistent bounds/recovery, no legacy investigate/verify/draft. Measure actual attempted model calls (3–5 target typical 24, no promise), MCP calls separately; no fake live evidence. Human-labelled synthetic small and realistic 24+ and >24 posting, criterion extraction/OR/AND/dedupe/minimums/eligibility, injection/unreadable/invalid/missing/duplicate output, completed Unknown vs absent vs pending. Pure score totals reconcile (5/8 = 62.5%), no score while pending, eligibility/unscored separate; filters and selected evidence no model calls. Targeted AppTest and actual Playwright if available: every reachable screen/state (inputs empty/populated, progress, results/reopened, partial, failures, exposed settings or legacy), 1440×900, 390×844 and 320 CSS px reflow, 200% text where possible; actual screenshots, keyboard, visible labels/status, contrast/legibility and no clipped main content. Record visual gate pending if unable to render. Only affected tests, at most one justified shared-contract regression; no old R8 full live or draft/export test journey. No paid R9 tests authorized; preserve prior ledger, no reset/new allowance. Offline scripted outcomes not live accuracy. Log actual results and limitations, retain historical gates as history.


## 12. R10 evidence-appropriate assessment (R10 baseline)
Follow [R10 `7](R10_ASSESSMENT_POLICY.md#7-gold-fixtures-and-focused-acceptance-gates-offline-no-wasted-tests) A1–A8. Human-labelled synthetic cases: category vs type, exact job anchors, multi-criterion line, objective eligibility vs interest, behavioral/technical/preference differences, would be advantageous, mixed AND/OR, >24, malformed/foreign/duplicate/omitted IDs/minimum, no silent exclusion. Strict actual grade flow with real MCP and mocked native structured classification/grade direct/optional paths, one bounded follow-up over retries, no external evidence, actual attempt counting, source and prior scores preserved. Qualitative exact evidence supports but never proves trait; interest explicit or needs confirmation; all qualitative verdicts independent of numerical denominator. 4/5=80% example, N/A no qualifications, unresolved extraction/pending scored no final, unscored pending distinct, old scores unchanged. Focused AppTest and actual affected visual checks, no unnecessary tests/legacy R8 live gate or paid calls; report real results and limitations, mocked output not live semantic accuracy.
