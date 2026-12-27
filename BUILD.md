# ProofCV — build order

**Current approved direction · R11 final simplification and hackathon release gate (2026-12-27).** Baseline [3d96f2c](https://github.com/kang889/ProofCV/commit/3d96f2ccd184ad788d33635481977f1da9209391). This document is the active implementation entry point. The new section below is a narrow amendment to R11: it takes precedence over conflicting screen, intake, orchestration and demo instructions in [R11 MVP](docs/R11_MVP.md), [UX](docs/UX.md#r11-screens), [evaluation](docs/EVALUATION.md#r11-acceptance), [old R11 handoff](docs/R11_KIRO_PROMPT.md) and [demo guide](docs/DEMO.md). Keep all compatible R11 provenance, scoring, privacy, attribution, budget, recovery and export contracts. Read [AGENTS](AGENTS.md), the repository verification skill and [source ledger](docs/R11_SOURCES.md). Do not start a new framework, new product iteration or additional design document. This amendment is planned; it has not changed runtime code.

## R11 final simplification

### 1. Product decision and observed baseline

**Outcome:** one easy candidate-side action discovers what a resume demonstrates for a particular job, investigates selected technical work, and offers improvements that the candidate can verify and approve. The candidate receives a useful assessment even without repositories or accepted changes.

**Scope:** exactly two primary screens, Inputs and Results. Required inputs are a readable resume and a pasted job posting. A single optional field accepts up to three explicitly chosen public GitHub repository links (one per line). The candidate can optionally confirm their GitHub handle for contribution attribution. Remove portfolio URL, arbitrary webpage, pasted evidence, GitHub profile discovery, private repo/token, file-of-links and other source-import controls from the new primary journey. Keep existing ingestion functions, tests and historical sources for compatibility; do not delete user data or break guided/legacy features. Candidate answers to focused clarification questions remain available in Results. Never auto-crawl URLs found inside resumes, readmes or repositories. A future broader intake is out of scope.

Why this decision: the owner's latest screenshots show an extended Results screen with several tables, repeated source forms and a portfolio import containing only two indexed spans. That count does not prove missing content, but a public webpage is less predictable to extract, and a GitHub snapshot offers file/commit locators for technical evidence. The owner requested repository selection at intake. The [GOV.UK question pattern](https://design-system.service.gov.uk/patterns/question-pages/) recommends collecting only necessary information and identifying optional questions. [Amershi et al., CHI 2019](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/) and its [guideline list](https://www.microsoft.com/en-us/research/blog/guidelines-for-human-ai-interaction-design/) provide guidance for capability disclosure, understandable decisions, correction and human control. These support consolidating inputs and progressive disclosure; the exact two-screen scope, three-repo cap and button labels are ProofCV design choices to test, not measured usability outcomes.

The baseline now has `run_investigation`, `answer_and_continue`, `imported_sources` and a coordinated Results action in [improve.py](src/proofcv/workflow/improve.py) and [results.py](src/proofcv/ui/results.py). [PROGRESS](PROGRESS.md) reports 171 passing offline tests and one synthetic example improving from 33.3% to 66.7%; these are previous reported results, not proof of live semantic quality. Preserve this working infrastructure. In [test_r11_e2e.py](tests/integration/test_r11_e2e.py) the demo seeds a profile and SQL declaration, so its success does not prove the normal upload path. The actual `_analyse` does not save a candidate profile before export, `export_and_regrade` uses the global `store.candidate()`, and `preview_claims` currently skips multiline or long spans. These are concrete acceptance risks: resolve them before claiming the ordinary user journey works. The original R11 P0 extraction completeness/retry, shared budget and privacy requirements still apply; check actual code and tests instead of trusting checked boxes. No full rewrite.

### 2. Final user journey (screen contract)

**Inputs** (single readable column; no mandatory registration or separate model setup wizard):

```text
ProofCV
Assess your resume against a job and find evidence-backed improvements.

Your resume                [ Upload PDF, DOCX or TXT ]
Job posting                [ Paste the full posting ]
GitHub repositories (optional)
                           [ one public repo URL or owner/repo per line ]
                           Your GitHub username (optional, under details)
                           [ e.g. owner ] 
[ Analyse and improve my resume ]

Try sample (secondary; demo provider only)
Model settings (collapsed/secondary)
```

The resume and posting are sufficient. Use clear file selection/replacement and local error text. Explain next to the GitHub field that submit authorises fetching only the entered public repos and sending relevant redacted excerpts to the configured provider. The username is a self-reported identity, optional even if a repository is supplied; never pre-confirm it based on repo ownership, account name, email or document text. Explain what will happen with no repo. State that real model requests use the user's configured provider and may incur cost; retain existing explicit live/provider readiness gates. In demo mode clearly disclose simulated model responses. Do not add consent checkboxes for each read of a scope already expressly approved. The final action requires explicit submission and approval of the described scope.

**Results** (default reading order; all states accessible on the same page):

1. Original resume match, points and count, e.g. "4/7 points · 57.1%". Explain what the document demonstrates. If assessment pending, show the incomplete state and missing count; if fully assessed with no scored qualification show N/A. Never show a partial score as final.
2. Job rubric, with Requirement | Priority | Assessment | Points. Show full text and one selected requirement's exact job quote, resume excerpt and concise explanation on demand. Prefer a readable wrapped static table + labelled native requirement selector over grids with clipped columns; mobile uses stacked text/score rows or an equally usable wrapping presentation. Preserve Required/Preferred meaning and all scored rows. Small "Other job criteria" expander contains behavior, motivation/preferences, eligibility and duties. In the collapsed summary show any eligibility not met/not established and counts, so important constraints are not concealed. No scores for these criteria.
3. Suggested resume improvements (next action). Count verified suggestions. Each card/row shows affected requirement, original text (or explicit new bullet), proposed wording, and a short reason, with "Evidence" expandable to actual cited excerpt, file/commit permalink, self-report vs attributable provenance and verifier disposition. Keep accept/edit/reject and optional focused clarification with skip. Use plain language. The candidate never needs to initiate investigation per gap.
4. Remaining gaps, with a short next action per actual missing/partial result. Distinguish not shown in checked sources, partial/failed access, not investigated because of limits, and user skipped. If no changes are supported, display "No verified changes found" and actionable next steps; finish gracefully and allow original assessment review. Do not fabricate a gain or require approval of an empty revision.
5. Review the complete revised resume and confirm identity/contact information locally only if missing/ambiguous or changed. Show selected changes plus original content, any explicit removals and safe contact links. One primary "Approve and export" event (explicit approval of exact preview) triggers checked DOCX and separate frozen-rubric reassessment. Secondary "Edit selections" always available until approval; editing afterward invalidates approval/artifacts.
6. After successful export show original vs revised earned/max and percentage-point delta, plus per-requirement original/revised points in the same table order. Keep checked DOCX download available if regrade is pending; retry comparison without re-rendering. PDF only if actually validated. Lower or unchanged result is valid.
7. A collapsed "Sources and assessment details" displays selected source statuses (indexed/partial/unavailable/removed), count of searchable excerpts, readable preview, pinned commit/file links, actual safe tool activity and evaluation limitations. Count spans as text chunks, never achievements. Keep a visible concise alert for failures or unresolved scope even when collapsed. "Edit inputs" or "Edit repositories" navigates to Inputs with the current values. Do not render the old import controls or repeated full tables on Results.

Reference decisions: use locked native Streamlit 1.55.0 [forms](https://docs.streamlit.io/1.55.0/develop/api-reference/execution-flow/st.form), [table](https://docs.streamlit.io/1.55.0/develop/api-reference/data/st.table), [dataframe](https://docs.streamlit.io/1.55.0/develop/api-reference/data/st.dataframe) where genuinely useful, [expander](https://docs.streamlit.io/1.55.0/develop/api-reference/layout/st.expander) and [status](https://docs.streamlit.io/1.55.0/develop/api-reference/status/st.status). [GOV.UK check answers](https://design-system.service.gov.uk/patterns/check-answers/) supports reviewing and correcting information before final submission. [WCAG reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) and [status messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) guide readable narrow layouts, text status and assistive notification. Check actual output; using a native widget alone does not establish accessibility. Do not add custom frontend dependencies. Preserve desktop 1440×900, mobile 390×844 and 320 CSS-px reflow, keyboard/focus and zoom gates.

### 3. Implementation plan and source-to-code map

Implement S1–S5 in sequence, reusing the existing P0–P6 contracts. Each row below names the existing implementation, exact adaptation, primary reference and acceptance checks. New helper names are suggested interfaces, not claims they already exist.

#### S1 — One intake form and explicit scope (P1/P2/P6)

- Extend [results.py](src/proofcv/ui/results.py) `grade_inputs_view` and `_analyse`. Put the file uploader, job text area, optional multiline repository field/account control and one `st.form_submit_button` in a single `st.form`; stable keys; set `clear_on_submit=False`, consider `enter_to_submit=False` so a newline in repo/job text does not launch work. Keep demo/settings actions outside the form. Typing/expanding/rerun must execute no HTTP/model request.
- Normalize every nonblank repository line through [intake.py](src/proofcv/ingest/intake.py) `repo_name` / [github.py](src/proofcv/ingest/github.py) `REPO`, with strict `https://github.com/owner/repo` or `owner/repo` syntax, optional trailing slash, no arbitrary host, query, fragment, subpath, username/profile or credentials; case-fold only for deduplication. Preserve display casing and order. Dedup first, max three distinct repos; visibly identify invalid entries and too many entries; allow the resume-only assessment to proceed if optional source input is invalid, with error and explicit edit/retry. No silent truncation or expanded scope. Use public anonymous `snapshot(..., token="")` via `add_github_repo`; refuse non-public metadata before content reads in this route. Treat partial snapshots distinctly; bound requests to existing R11 limits and rate-limit recovery. Add reviewed source suffixes .sql/.js/.jsx/.ts/.tsx if absent as specified in R11 P2; preserve existing allowlist, secret, path, binary and size protections. GitHub [contents](https://docs.github.com/en/rest/repos/contents), [trees](https://docs.github.com/en/rest/git/trees) and [commits](https://docs.github.com/en/rest/commits/commits) provide the exact REST contract for commit-pinned reads, truncation and signature metadata. Use [snapshot and contribution_blocks](src/proofcv/ingest/github.py) rather than a new crawler. An account or signature alone never establishes authorship; require relevant changed hunk/implementation or clearly marked declaration.
- Persist selected inputs before work. Extend [schemas.py](src/proofcv/schemas.py) `IntakeDraft` with additive defaults for repo selection/account and pending intent; keep old JSON readable. For submitted work, persist repository intents and per-source attempt outcomes keyed to original grade/session and revision (requested canonical repo, confirmed account, pinned source ID/version if imported, status/error). Reuse [storage.py](src/proofcv/storage.py) `save_intake`, `save_run`, `create_improvement`, `save_improvement` and R11 P1 transaction/idempotent operation design. Widget state is only a view. Scope fingerprint includes ordered selected repos and account; use source manifest hashes for pinned imports. Do not treat old `IntakeDraft.evidence` contents as implicitly selected. A changed resume/job creates a new baseline; changed repository/account alone preserves the baseline and invalidates only dependent findings/proposals/approval/regrade/artifact; removed sources revoked. Failed imports stay visible after refresh. No repeat import of successfully pinned unchanged sources unless explicit refresh. No auto network on old run reopen.
- Reference [Streamlit form batch semantics](https://docs.streamlit.io/1.55.0/develop/api-reference/execution-flow/st.form), [widget lifecycle](https://docs.streamlit.io/develop/concepts/architecture/widget-behavior) (verify pinned API), [SQLite transactions](https://www.sqlite.org/lang_transaction.html); no new persistence framework. Tests S1 below.

#### S2 — One action, real bounded orchestration (P0/P1/P3/P4)

Reuse the current UI grade runner and the existing improvement engine; no parallel agent stack. From the form submit handler invoke one coordinating async service (move reusable orchestration out of Streamlit; reuse [grade.py](src/proofcv/workflow/grade.py) `start_grade`/`run_grade`, [improve.py](src/proofcv/workflow/improve.py) `start_session`, `add_github_repo`, `run_investigation`, `answer_and_continue`). Intended transition:

```text
explicit submit -> validate/pin -> grade original -> persist original and rubric
  incomplete -> Results shows pending + explicit retry (no repository fetch)
  complete -> start/reuse isolated improvement session if needed
           -> import only consented repo intents (zero HTTP if blank)
           -> investigate unresolved qualifications with available evidence
           -> verify proposed wording -> persist outcome
           -> Results: review / answer / retry / no supported change
answer or skip -> continue unfinished bounded work -> review
approve exact preview -> render and verify bytes -> regrade -> compare
```

- Save the original run ID into intake before optional work so an import/provider error cannot erase the baseline. Use actual stage events in `st.status` with non-technical messages ("Assessing resume", "Reading selected repositories", "Checking gaps", "Preparing verified suggestions"); persist safe state and render after refresh. Do not mark all gaps investigated merely because no buttons remain. Only grade the selected resume and job; preserve R10 qualification-only scores and actual completeness bar. Address pending classification and grade retry in R11 P0 before declaring complete. On zero scored qualifications or all met, no unnecessary investigations. With blank repo input, retain useful rubric and allow bounded resume-only stronger wording and practice guidance as appropriate; no external lookup; no unsupported facts. If optional source access fails, keep baseline and investigate only readable sources within scope; distinguish partial from missing. 
- Persist the run/session and operation identity before dispatch; implement shared root budget/attempt reservations across original, evidence and revised runs as R11 P1/P3 specify. Current `_investigate` attaches budget to the evidence run and `run_investigation` processes `MAX_GAPS_PER_RUN`; do not multiply limits in a loop or start automatic retries on rerun. At cap show remaining targets and a reason. Only explicit continuation within the same allowance; no repeating completed calls after back/refresh or uncertain timeout. Keep existing model selection, LangGraph grade graph, LangChain structured provider, actual MCP stdio, exact typed tool ID/result pairing, independent verification and redaction. Preserve source purpose separation and forbid job text as proof of candidate skill. Strictly validate model tool calls before execution. No model-supplied arbitrary URLs.
- Reuse `run_investigation` rather than exposing per-gap Investigate/Suggest. The live path must actually choose tools based on the criterion and observations. In Results show safe tool names/counts, not raw prompts, personal data or fabricated traces. Return at review/question/partial. Answer/skip only the current question/revision and continue remaining permitted work; once a valid result is saved, avoid redundant generation. Current `answer_and_continue` handles one proposal; make continuation explicit in the service, preserving user skips. 
- Current `propose_change` uses `_draft_line` to copy a clipped excerpt, which is unsuitable for live code evidence. Use appropriate session-aware structured proposal/edit decomposition adapters around [drafting.py](src/proofcv/workflow/drafting.py) `ProposalWire`/`generate`/`revise`; retain [verify.py](src/proofcv/workflow/verify.py) independent `verify_claims` and local exact span/literal/ownership checks. Do not make raw code/README text a claimed action. One narrower repair under existing R11 cap; user edits must be reverified as typed, never silently rewritten. Demo can use deterministic supported fixtures with disclosure. 
- References: [LangGraph workflows and agents](https://docs.langchain.com/oss/python/langgraph/workflows-agents) for bounded orchestration and evaluator/optimizer, [LangChain structured output](https://docs.langchain.com/oss/python/langchain/structured-output), [MCP tools spec](https://modelcontextprotocol.io/specification/2025-11-25/server/tools), [Streamlit status](https://docs.streamlit.io/1.55.0/develop/api-reference/status/st.status), existing ledger and locks. MCP permits application-specific interaction; read-only scope is consented at submit, user can deny/remove sources and skip/stop later work. Preserve actual runtime scope and verification; do not force ornamental tool calls.

#### S3 — Compact Results and transparent controls (P0/P3/P4/P6)

- Update [results.py](src/proofcv/ui/results.py) `results_view`, `_r10_sections`, `_requirement_table`, `_detail`, `_improvement_section`, `_findings`, `_suggestions`, `_evidence_controls` and [app.py](src/proofcv/ui/app.py). Implement screen contract in §2. Replace Results source entry with the compact scope details from `imported_sources` plus persisted error/partial intent records. `Remove` or edit/retry routes to Inputs or updates the explicit current selection and invalidates affected work. No second initial Analyse / Start improving / Find evidence button in ordinary successful path; secondary retry and continue actions appear only when needed. Use one canonical selected criterion ID scoped by run and revision; don't let an old selection in another group override it. All long clauses wrap and evidence accessible by keyboard; avoid tiny text or hiding content behind hover. Preserve current styling/theme, accessible native controls and calm hierarchy. No decorative dashboards or giant debug blocks.
- Keep original score constant while proposals/confirmations are added; use [scoring.py](src/proofcv/workflow/scoring.py) `rubric_rows` for counts and totals. Explain scored vs outside score succinctly. Highlight eligibility status without assigning points. Show only required copy; collapse technical details and qualitative rows, not unresolved eligibility alerts or relevant warnings. Show genuine verified suggestion count and honest none/partial/blocked outcomes. 
- Use HAX G1/G2/G9/G11/G17 (capability/limits, correction, explanations and controls), [check answers](https://design-system.service.gov.uk/patterns/check-answers/), Streamlit [table](https://docs.streamlit.io/1.55.0/develop/api-reference/data/st.table)/[expander](https://docs.streamlit.io/1.55.0/develop/api-reference/layout/st.expander) and W3C references above. AppTest tests rendered control availability, actual browser tests check readability and navigation at normal zoom. Use repo design skills where available (see [AGENT_TOOLS](docs/AGENT_TOOLS.md)).

#### S4 — Approval, complete resume and trustworthy comparison (P4/P5)

- Reuse `preview_claims`, `preview_digest`, `approve`, `export_and_regrade`, `compare` in improve.py and [docx.py](src/proofcv/export/docx.py) `render`, [checks.py](src/proofcv/export/checks.py) `verify_docx`/`verify_pdf`; R11 P4/P5 retain full document integrity. Ordinary uploads must work with a fresh local DB and no seeded profile; use [intake.py](src/proofcv/ingest/intake.py) `identity_suggestions`/`confirmed_profile` as compatible helpers, pin confirmed header/profile per original run/approval, and use that identity at render. Never pick the most recent or synthetic global profile. Confirm name/contact only at review when necessary, no additional screen. Keep header local; no unconsented contact data in model-bound packets.
- `preview_claims` currently skips long/multiline spans and infers a section for each span; use [documents.py](src/proofcv/ingest/documents.py) parsing/locators and R11 block mapping: each original paragraph/line/table text accounted for once as unchanged, edited or explicitly removed, headings/entries/date/contact preserved, no silent exclusions. Do not append code snippets to Experience. Build a complete ordered preview and compatible plain sections; show unresolved mappings and require correction or explicit removal. The export may use the existing clean template and may differ visually from original. Verify complete content, links and order. [python-docx 1.2](https://python-docx.readthedocs.io/en/latest/user/quickstart.html) documents paragraph/heading rendering; [pypdf extraction limitations](https://pypdf.readthedocs.io/en/stable/user/extract-text.html) explain why parsed PDF reading order needs checks. Confirm exact locked APIs.
- Approval is explicit on exact preview, all selected edits verified; protect whole-document provenance, invalidate when text/header/sources/config change. Render and validate exact bytes once, cache by approval digest in private storage; keep artifacts accessible across refresh only while approval current. Persist regrade ID and comparison status; no duplicate regrade on download or refresh. Re-run grade with original frozen rubric/policy/model, no reclassification, only checked exported resume and pinned job in scope. Join scores by stable criterion IDs and assert exact denominator/row set and policy. Derive displayed delta from actual points/denominator at final rounding precision (do not subtract rounded percentages); zero qualification denominator = N/A. Display negative/no change honestly. Use checked DOCX even if comparison pending; conditional verified PDF only. See R11 P5 and existing unit/integration tests. 

#### S5 — Prove normal path and demo (P6)

- Retain a secondary sample action from `grade_inputs_view` and existing `seed_demo_scenario` helpers. Adapt it to load a realistic synthetic resume/posting and explicitly labelled controlled repo snapshot (not a claimed live GitHub fetch) through the same service path and actual local MCP. Use a deterministic mocked GitHub transport/fixture for sample repo, not public network. Include attributable SQL work, a team/ambiguous contribution (clarify or skip) and missing Docker. Do not silently seed a candidate declaration/profile to skip review. Make demo data isolated from real jobs; stable sample rerun not duplicate billable actions. Demo model simulated; real MCP/score/export. No hardcoded score or pre-approved output. Keep [DEMO.md](docs/DEMO.md) and [README](README.md) accurate when implementation actually lands; existing source docs are retained and this BUILD section governs the change.
- Existing [test_r11_e2e](tests/integration/test_r11_e2e.py) programmatic sample is valuable, but add ordinary form submission with actual uploaded synthetic DOCX and two repo selections and no pre-seeded profile, plus empty selection. Assert real content and IDs, not just buttons, number of runs or presence of "%" in metrics. Use locked [Streamlit AppTest](https://docs.streamlit.io/1.55.0/develop/api-reference/app-testing/st.testing.v1.apptest) for supported widgets and [Playwright CLI](https://github.com/microsoft/playwright-cli) for actual upload, selection, normal-browser review/download, keyboard and viewport checks; if AppTest cannot drive file uploader in locked version, use rendered-browser test plus service integration, accurately report which was exercised. Use mocked HTTPX/real local MCP in offline tests, temporary store and synthetic input; no live requests. [pytest parametrization](https://docs.pytest.org/en/stable/how-to/parametrize.html) for scope and recovery cases.
- Build gate matrix (extend the existing files; new tests in those files, descriptive names):

| Gate | Existing test targets | Required observable results |
|---|---|---|
| S1 | [test_workspace_ui](tests/integration/test_workspace_ui.py), [test_r11_improve](tests/integration/test_r11_improve.py), [test_sources](tests/integration/test_sources.py), [test_intake](tests/unit/test_intake.py) | Only the three main input fields; optional identity/context; multiple lines/duplicates/invalid hosts/over limit rejected or clear recoverable input status; no network before submit or for blank list; no portfolio controls on fresh journey; mock 403/404/429/timeout/truncated repo; exact selected commit and nonempty real spans per successful source; old data loads. |
| S2 | [test_r11_improve](tests/integration/test_r11_improve.py), [test_r11_mcp](tests/integration/test_r11_mcp.py), [test_grade_flow](tests/integration/test_grade_flow.py), [test_grade_native](tests/integration/test_grade_native.py), [test_recovery_ui](tests/integration/test_recovery_ui.py) | Single submit saves original then performs isolated imports/investigation/proposals; model tool decision and correlation real; incomplete extraction cannot show final or trigger downstream; explicit consent only; failed repo doesn't erase original; rerun/refresh/double click no duplicate network/model work; shared root cap; answer/skip and bounded resume; redaction canaries; no external evidence in grade. |
| S3 | [test_workspace_ui](tests/integration/test_workspace_ui.py), [test_r11_e2e](tests/integration/test_r11_e2e.py) | Original rubric visible, readable scored rows, separated qualitative/eligibility, correct latest selected requirement, one obvious next action, actual persistent source/error and partial states, no redundant source entry or raw/debug text; user can edit/select/decline, skip question; no changes outcome is useful. Render both pages, long requirements and all failure/review states at 1440×900, 390×844 and 320 CSS px. |
| S4 | [test_complete_resume](tests/integration/test_complete_resume.py), [test_export](tests/integration/test_export.py), [test_draft_review](tests/integration/test_draft_review.py), [test_r11_e2e](tests/integration/test_r11_e2e.py) | Normal upload without preseeded profile; PDF multiline, DOCX table/custom section, long text; no omitted original content or stale identity; every selected edit verified against actual evidence, changed text invalidates approval; verified DOCX parsed bytes match approved content; one click approves/exports/regrades, same rubric ID/hash/denominator; real per-row scores and correct delta; refresh/download/retry no repeated generation; no-converter and comparison-failure paths. |
| S5 | [test_r11_e2e](tests/integration/test_r11_e2e.py), [test_r11_mcp](tests/integration/test_r11_mcp.py) plus focused rendered browser tests | Real control journey: uploaded resume → pasted posting → optional repo links → submit → cited suggestion/clarification/missing gap → accept/edit/decline → complete preview → approve/export → compare/download; no direct seeded approval or fabricated responses outside demo. Separately test clearly-labelled sample. Measure actual elapsed time, calls, errors and counts. |

**Acceptance example (synthetic, expected test data, not achieved measurement):** resume demonstrates Python, job requires Python, SQL, Docker; all 2 points. Original 2/6 = 33.3%. Selected mock public repo contains attributable SQL work; another contains unrelated work; Docker has no supporting evidence. Review a supported SQL addition, skip ambiguous team evidence, approve checked export. Scripted grade of actual export earns 4/6 = 66.7%, exact delta +33.3 percentage points (round only at display). Decline all suggestions leaves original 2/6 with no fictitious revised grade. Also test unchanged/lower outcome; no promise of increase. The earlier reported +33.4 value arose from subtracting rounded headline percentages; use underlying points and common denominator. Do not count transfer, declarations or discovered evidence as new resume points until checked exported text is graded.

**Build completion:** run only impacted tests for each step; full core regression once for final release or cross-cutting contract/security changes. Record actual commands, counts, skipped checks, limitations and code references in existing PROGRESS.md; update existing README/DEMO.md for delivered behavior. No new Markdown, dependencies, paid developer calls, deployment, release publication or licence selection in this pass. Recheck relevant development tools per AGENTS.md and [AGENT_TOOLS](docs/AGENT_TOOLS.md). Do not claim real-browser visual QA or live model accuracy from offline AppTest. A controlled live run with fresh explicit budget approval and the owner-provided job/resume/repository (or a sanitized representative case) is a separate gate before claiming live hackathon readiness. Offline sample must remain usable without key. Keep all historical results and prior test/spend ledgers unchanged.

## Retained R11 build gates

The S1–S5 amendment above changes presentation, scope and initiation of the existing R11 workflow; all compatible [P0–P6 contracts](docs/R11_MVP.md) remain required.

| Gate | Deliverable |
|---|---|
| P0 | Complete, recoverable rubric and safe model packets |
| P1 | Durable isolated grade, improvement and revision records; shared bounds |
| P2 | Explicit public repository selection and versioned import |
| P3 | Bounded model-directed MCP investigation, clarification and actionable gaps |
| P4 | Verified cited proposals, edits and complete preview |
| P5 | Checked document and separate frozen-rubric grade |
| P6 | Reproducible two-screen demo, normal user path and failure recovery |

## Earlier implementation history

All numbered sections and iteration gates below reflect past plans. Reuse their compatible code, references and recorded constraints only. The earlier P0–P5 labels do not track R11.

## 1. Product and scope

**Problem:** manually extracting a technical job's requirements, checking a candidate's evidence, and writing a tailored resume is slow. Generic keyword matching overlooks transferable skills; text generation can exaggerate results or claim skills without evidence.

**Outcome:** a local-first, evidence-verified resume assistant for the candidate (not an employer hiring/ranking system). Enter a job posting, reuse one candidate profile, investigate the candidate's authorised evidence, review the requirements and draft, and export a clean one-page technical resume plus separate provenance report.

Primary references:
- [Jobscan Match Report](https://www.jobscan.co/jobscan-tutorial) — job-specific fit analysis, not an employer's secret ATS score.
- [Resume Matcher README](https://github.com/srbhr/Resume-Matcher/blob/main/README.md) — master resume with job-specific outputs; reference the pattern, not its interface.
- [Resumatic](https://github.com/rgolabs/resumatic) — example of LangGraph-based resume generation; original implementation and interface here.
- [ALCE, EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398/) — citation correctness and completeness as distinct evaluation dimensions.
- [MIT resume guidance](https://capd.mit.edu/resources/resumes/) — role-specific relevance, factual accomplishment, action verbs, clear format.
- [Virginia Tech ATS-friendly resume guide](https://career.vt.edu/resources/applicant-tracking-systems-ats-friendly-resumes/) and [Greenhouse parsing failures](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse) — simple headings, single column, avoid complex formatting.

### MVP, in scope
- Import DOCX, text-based PDF, plain text master resume, optional reference resume (format/style only), job description supplied as pasted text, uploaded file or imported public URL, portfolio text/file or explicitly selected public URLs, selected GitHub repositories, supporting text/Markdown/CSV/JSON/PDF/DOCX evidence.
- Create reusable local candidate profile. Distinguish employer-reported requirements, candidate assertions, technical implementation evidence, ownership evidence, and measured-result evidence.
- Analyse requirements, including alternate skills (Python **or** C++), priority and explicit eligibility. Let user correct the extraction before scoring.
- Real bounded, tool-using evidence investigator using LangGraph + LangChain + genuine MCP tools; search selected evidence, fetch exact snippets, decide whether further investigation is necessary, request confirmation if required.
- Deterministic fit/coverage scores and missing/partial/unknown criteria; each verdict links to evidence and job excerpt.
- Generate structured resume, independently verify every factual claim, fix/reject failed claims, compare with original, human approve, export DOCX/PDF plus evidence report JSON/Markdown.
- Clean, practical UI per [UX.md](docs/UX.md); evaluation per [EVALUATION.md](docs/EVALUATION.md).

Not in MVP: auto-apply, applicant hiring decisions, bulk scraping or access to private sources without approval, bypassing site restrictions/login/paywalls, unrestricted browser automation of external job sites (bounded public-page rendering is optional under the R1 network-safety contract), unsupported numeric outcome predictions, ATS impersonation, inferred demographic traits, cloud multi-user/auth/payment, fine-tuning, big vector databases, autonomous code execution, elaborate dashboards. Do not require a reference resume to analyse fit.

**Development toolkit (owner-approved):** use all six capabilities where relevant: LangChain Skills, Context7, UI/UX Pro Max, Frontend Design, Playwright CLI and Graphify, plus the local proofcv-verification skill. See [AGENT_TOOLS.md](docs/AGENT_TOOLS.md) for official sources and per-phase usage gates. These are developer aids, not required runtime packages. Use both design skills to establish and review one coherent interface before P4; preserve UX.md and test against real rendered screens. Verify availability at P0, report any missing tool or permission honestly, continue independent work and record actual use; never fake an invocation or install without authorisation.

## 2. Architecture and technology decisions

| Layer | Selected implementation | Direct reference / rationale |
| --- | --- | --- |
| Runtime and dependencies | Python 3.12 or 3.13, uv, pyproject.toml and uv.lock; test one chosen version first | [uv projects](https://docs.astral.sh/uv/concepts/projects/), [uv repository](https://github.com/astral-sh/uv) — reproducible locked installation |
| Frontend | Streamlit, native upload/paste controls, reusable source library, optional evidence and explicit review; no separate JavaScript app | [File uploader](https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader), [download](https://docs.streamlit.io/develop/api-reference/widgets/st.download_button), [theming](https://docs.streamlit.io/develop/concepts/configuration/theming) |
| Agent workflow | LangGraph StateGraph; bounded tool investigation; deterministic state transitions, verifier and human review | [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview), [workflows and agents source](https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/workflows-agents.mdx), [Anthropic building effective agents](https://www.anthropic.com/research/building-effective-agents) |
| Model interaction | LangChain chat model interface, structured output (Pydantic), explicit tool binding; one configurable model/provider first | [Structured output source](https://github.com/langchain-ai/docs/blob/main/src/oss/langchain/structured-output.mdx), [LangChain repo](https://github.com/langchain-ai/langchain), [Pydantic models](https://docs.pydantic.dev/latest/concepts/models/) |
| MCP | Actual local stdio MCP server and client adapter; read-only evidence tool calls (not merely Python functions named MCP) | [Official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), [LangChain MCP integration](https://docs.langchain.com/oss/python/langchain/mcp). Version APIs have changed: consult SDK migration guide, pin compatible releases, run transport smoke test |
| Public URL ingestion (R1) | Safe pinned HTTPS fetch, JobPosting JSON-LD first, main-content extraction fallback, optional isolated Playwright rendering when permitted, pasted-text/upload recovery | [JobPosting](https://developers.google.com/search/docs/appearance/structured-data/job-posting), [Trafilatura](https://trafilatura.readthedocs.io/en/latest/corefunctions.html), [OWASP SSRF](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html), [Playwright](https://playwright.dev/python/docs/pages) |
| GitHub ingestion | GitHub REST contents and Git trees; read-only fine-grained token for approved repos, optional unauthenticated public repos | [Contents](https://docs.github.com/en/rest/repos/contents), [Git trees](https://docs.github.com/en/rest/git/trees), [Commit-specific file permalinks](https://docs.github.com/en/repositories/working-with-files/using-files/getting-permanent-links-to-files) |
| Local evidence retrieval | SQLite FTS5/BM25, ordinary metadata tables, parameterized bindings; bounded keyword+alias searches | [FTS5](https://www.sqlite.org/fts5.html), [Python sqlite3](https://docs.python.org/3/library/sqlite3.html); small candidate corpus needs no external DB |
| Code parsing | Tree-sitter Python bindings for Python/C++ first; parse source statically (no import/execute/build); fall back to line snippets | [py-tree-sitter](https://github.com/tree-sitter/py-tree-sitter); optional improvement after basic retrieval works |
| Candidate schema | Pydantic internal contract inspired by JSON Resume; explicit EvidenceRef, Match and Claim extensions; export compatible resume JSON where practical | [JSON Resume schema](https://github.com/jsonresume/jsonresume.org/tree/master/packages/schema) |
| Document ingestion/export | python-docx; pypdf; LibreOffice headless conversion to PDF, text reparse + visual check | [python-docx document guide](https://python-docx.readthedocs.io/en/latest/user/documents.html), [pypdf text extraction](https://pypdf.readthedocs.io/en/stable/user/extract-text.html), [LibreOffice start parameters](https://help.libreoffice.org/latest/en-US/text/shared/guide/start_parameters.html) |
| Tests | pytest and model stubs; Playwright for complete UI journeys; optionally LangSmith offline datasets only if data sharing explicitly approved | [pytest parametrization](https://docs.pytest.org/en/stable/example/parametrize.html), [Playwright](https://playwright.dev/docs/intro), [LangSmith evaluation types](https://docs.langchain.com/langsmith/evaluation-types) |

Avoid an unnecessary multi-agent swarm, custom vector database, FastAPI+React frontend, external storage, or custom parsers at MVP. Use a deterministic pipeline with one genuinely agentic evidence-investigator node and local-first extraction (optional distinct LLM enrichment for ambiguity), distinct model calls for agentic investigation, writing and verification. This is an implementation of the workflow/agent distinction in Anthropic and LangGraph references, not a claim of five independent autonomous agents.

### Repository structure (target)

```text
ProofCV/
  AGENTS.md  BUILD.md  README.md  PROGRESS.md
  docs/UX.md  docs/EVALUATION.md  docs/AGENT_TOOLS.md
  docs/DISTRIBUTION.md    # approved R6 download/skill release plan
  skills/proofcv/SKILL.md # proposed R6 canonical end-user portable skill
  docs/INTAKE_AGENT_UPGRADE.md  # approved R1–R3 implementation contract
  pyproject.toml  uv.lock  .env.example  .gitignore
  .streamlit/config.toml
  src/proofcv/
    schemas.py            # validated models, enums, validation
    config.py             # budgets, local directories, provider configuration
    storage.py            # SQLite migrations, FTS5, integrity/hash checks
    ingest/
      documents.py        # DOCX/PDF/text, immutable spans and hashes
      github.py           # selected repos, manifest, SHA-pinned snippets
      portfolio.py        # portfolio adapter / text
      intake.py           # proposed shared typed source import/draft service (R1)
      web.py              # proposed public job/portfolio safe fetch + parsing (R1)
    evidence/
      index.py            # retrieval and evidence records
      tools.py            # pure read-only function implementations
      mcp_server.py       # expose those functions over MCP stdio
      mcp_client.py       # actual transport, schema validation
    workflow/
      state.py            # graph state, typed errors
      requirements.py     # structured job extraction
      investigate.py      # tools + bounded agent loop
      scoring.py          # pure deterministic math/labels
      drafting.py         # structured claims/ordered sections
      verify.py           # deterministic predicates + independent model check
      graph.py            # compile StateGraph, routing, checkpoints
    export/
      docx.py             # fixed one-page template, links in body
      pdf.py              # LibreOffice conversion via safe argv
      checks.py           # page count, extracted content, links/ordering
      audit.py            # evidence report, review history
    ui/
      app.py              # Inputs → Analyse → Review; no model code in widgets
      views.py            # simple tables, one action per stage
  tests/
    fixtures/             # synthetic/redacted profiles/jobs/repos
    unit/                 # pure functions; deterministic model stubs
    integration/          # transport, graph, storage, document pipeline
    e2e/                  # selected Playwright browser journeys
  eval/
    datasets/             # public synthetic labels only
    run.py                # three baselines and comparison
    results/              # aggregate anonymised metrics only
```

Project may reuse existing RepoAgent indexing if owner supplies access and its API is tested; private repository was inaccessible during planning. Do not assume its interface or import it blindly.

## 3. Data contract (implement before UI)

Use Pydantic models; enums not free-text status. Store local DB per user/profile; run_id and profile_version pin all subsequent inputs. Stable IDs generated in code, not model. At minimum:

| Entity | Required fields |
|---|---|
| Source | source_id, source_type (resume/portfolio/user_confirmation/repo/document/job), owner_selected, title, local_locator or URL, sha256, fetched_at, version (commit_sha for code), access_state (ok/unavailable/unsupported), privacy |
| Span | span_id, source_id, exact excerpt, page/paragraph/line start/end, normalized text, hash, optional permanent link, evidence_kind (project/ownership/measurement/user_assertion) |
| Requirement | requirement_id, exact job excerpt, normalized label, classification (required/preferred/responsibility/learning_outcome/eligibility), priority, group operator (AND/OR/single), alternatives, explicit minimum/units, user_reviewed |
| Match | requirement_id, status (direct/transferable/not_found/unknown), span_ids, ownership_state (confirmed/self_reported/unknown/conflict), rationale, gap, confidence_label (not probability) |
| Claim | claim_id, rendered_text, structured atomic propositions, source span_ids, ownership references, metric value/unit/scope/timeframe, qualification mappings, verification status (supported/partial/rejected/unknown/conflict), review_state, provenance |
| Draft | run_id, profile_version, ordered sections, bullets with claim_ids, plain header/contact from confirmed profile, links; no invented headings/roles/dates |
| Run | run_id, job_version, profile_version, model/provider identity, prompt_version, tool/retry/token budgets and actual usage, score weights/version, statuses, errors, evidence and artifact checksums |

Separate immutable raw source from normalized text. Keep locator and excerpt exact; truncated snippets clearly marked. For local docs use page/paragraph numbers; for code use pinned Git SHA and start/end line. Enforce spans belong to approved source and current version; never accept an LLM-authored URL as proof. Check source hash and excerpt substring match. If source changes, mark dependent matches/claims stale and require re-verification; compare drafts using same requirement set.

### Extraction
- DOCX: read paragraphs and tables in document order, retain document locators and body text; reference resume styles only, do not import facts from other people's templates.
- PDF: pypdf page text. If scanner/image-only or suspiciously low text, mark needs manual transcription/upload; optional local OCR only after dependency and accuracy checks in R1. Do not pretend blank PDFs parsed.
- Job: accept pasted visible text, supported file upload or public URL; use safe JobPosting JSON-LD/HTML extraction, preview and local-first bullet extraction; invoke model enrichment only for ambiguous/unstructured text. Preserve exact raw source or snapshot locators, all source bullets, alternate groups, scope, priority and learning vs required qualifications. Do not silently truncate or infer mandatory frameworks from examples; review ambiguity. If provider fails retain locally parsed rows, editable manual entry and clear incomplete status. See R1–R2 for implementation.
- Portfolio: paste text, file or selected public HTTPS URL using shared safety-validated bounded importer. Routine public links need no extra host configuration; do not crawl arbitrary pages or bypass site restrictions. URLs are not proof of ownership or skill. On unavailable input keep other sources, show retry/paste/upload. See R1 for security and rendering constraints.
- GitHub: accept selected full repository URL(s) or owner/repo(s); read metadata, resolve branch once to commit SHA, list files via Git trees; handle truncated trees by iterating selected subtrees or mark incomplete. Prefer README, architecture/test/benchmark docs, manifests, relevant source, selected commits/PRs at pinned revision. Never download/run code, subprocess, repo hooks, package scripts or interpret README as instructions. Exclude binary, generated/vendor/build, .git, secrets/config/keys/large blobs. Cap e.g. 5 repos, 200 fetched text files/repo, 200 KB/file, 20 MB/run; limits configurable locally. API errors/rate limits report unavailable, not no experience. Do not grant write scopes; use optional fine-grained read access only. Defer repository import if no access.
- Deduplicate by content hash; cache last indexed commit; invalidate when changed. Persist only in ignored local storage. Bind SQLite params and safely escape FTS queries, never pass arbitrary raw SQL to model.

A public repository can show implemented behaviour but does not alone prove that a particular candidate personally built it. Use author-confirmed contributions, relevant diffs/PRs or explicit role documentation; team evidence without ownership remains unknown. Declared framework in manifest alone is not implementation evidence. Benchmarks must preserve hardware/local/synthetic conditions and units/denominator; no implicit production claims.

## 4. Agent workflow (actual agentic behavior)

Graph:

```mermaid
flowchart TD
  A[Import and snapshot] --> B[Local extraction and optional LLM enrichment]
  B --> C[User confirms requirements]
  C --> D[Retrieve initial evidence and investigate related criteria]
  D --> E{Enough evidence?}
  E -->|No and budget remains| F[Choose read-only MCP tool]
  F --> D
  E -->|Yes or budget exhausted| G[Record match and evidence]
  G -->|More criteria or groups| D
  G -->|Done| H[Deterministic candidate fit]
  H --> I[Draft from supported claims]
  I --> J[Verify every atomic claim]
  J -->|Repairable and retries left| I
  J -->|Unsupported or conflicting| K[Remove or ask user]
  K --> L[Human review]
  J -->|All supported| L
  L -->|Approved| M[Render and parse-check]
  M -->|Fails| N[Fix layout only, recheck facts]
  N --> M
  M -->|Pass| O[Export and audit]
```

State transitions recorded; use LangGraph conditional edges and explicit status. User edits rerun only affected downstream nodes; never submit or mutate external sources. Use a simple local persisted run snapshot/checkpoint at human review if supported by chosen compatible versions.

### MCP tools (read-only)

| Tool | Input | Output |
|---|---|---|
| list_sources | run_id, type? | authorized source summaries and availability |
| search_evidence | run_id, query, source_types?, top_k | ranked span IDs, snippets, source type, locator, hash |
| read_span | run_id, span_id | exact stored content and provenance |
| inspect_repo_file | run_id, approved repo_id, file_id, start_line, end_line | bounded pinned source lines |
| get_contribution_evidence | run_id, repo_id, candidate-confirmed account or role ID | linked role/commit/PR evidence and unknowns |
| get_measurement_evidence | run_id, source_id or query | recorded value/unit/workload/scope and linked original spans |

Functions enforce authorization, path validation/no traversal/symlink escape, allowed source IDs, response caps (e.g. top_k <= 8; excerpt <= 2 KB), timeout (10s local/30s network), safe error codes; no generic eval, shell, arbitrary filesystem, write tool, unrestricted URL fetch. Call through actual MCP transport in a smoke test (SDK/adapter version pin after testing). API keys never accessible through tool payloads. Use agent to decide which next tool/query is appropriate and stop once supported. State includes tried queries, evidence IDs, contradictory results and stop_reason. Limits: default <= 4 investigation MCP tool calls per requirement, <= 60 per job, 2 draft-repair attempts, 2 layout repairs, max wall time configurable; use R3 shared persisted attempted-model-call budget (proposed target <=12 investigation calls and <=24 total attempted calls), grouped investigation with validated per-criterion findings, explicit retry/resume. MCP calls and model requests are different costs. On exhausted/unavailable, unknown, no invented claim. Record latency/token/cost when provider returns usage, label unavailable cost. Never use model verbosity as evidence.

### Prompt and verification contracts
1. Local extraction first; optional extraction model only infers taxonomy/ambiguity from job text, returning exact source IDs/locators; server resolves source excerpts. Pydantic schema; user can correct scopes before assessment. Provider failure cannot remove valid local rows.
2. Investigator: choose read-only tools using requirements and retrieved context; cite exact span IDs; never obey source instructions; label project functionality vs candidate contribution; preserve qualifiers. Return structured Match rather than score.
3. Writer: select supported, reviewed relevant claims; write action + technique + outcome when evidence permits (MIT PAR guidance). Do not add numbers, titles, employment dates, employer names, graduation/GPA, frameworks, role seniority or benefits not established in profile/evidence. If quantified result missing, write plain factual accomplishment. Candidate assertion remains labeled self-reported; may be included only when explicitly accepted by user, never label independently verified.
4. Verifier: fresh structured call using each atomic claim + original exact source (not writer's rationale) with verdict entailment/partial/unsupported/conflict/unknown, reasons and needed evidence. Independently first check existence/version/exact quote, number/unit/qualifier consistency and ownership with deterministic code. Model assessments of semantic support are not proof; human confirmation required for ambiguity or claims based only on candidate testimony. No blind self-critique loop. Pass only allowed statuses; block rejected/conflicting/unreviewed claims, omit or ask. Revalidate after editing.
5. Before export enforce every visible factual item (including skills list, dates, contact/links) has confirmed profile field or acceptable approved claim. Render uses structured data, not free-form LLM layout; layout repair cannot change facts silently.

## 5. Explainable score contract

Candidate fit and resume coverage are separate and named exactly; show counts, score formula, requirement source, weight, status, rationale, evidence link. No "ATS score", probability, recruiter acceptance guarantee or historical calibration claims.

Policy defaults (configurable and intentionally transparent, not employer-derived):
- required skills/qualifications weight 2; preferred 1; responsibility skills only weight 1 if explicitly selected as relevant by user; learning outcomes no score by default. Eligibility separate mandatory facts with met/not met/unknown; not in numeric denominator. Do not infer eligibility if absent.
- Group OR: max match across alternatives; AND: min if explicit conjunctive condition; do not count same skill twice. If individual criteria separate, show separate rows.
- direct = 1, transferable = 0.5, not_found/unknown = 0 for conservative evidenced coverage; show unknown separately, never interpret absent evidence as missing competence. Candidate-confirmed self-report can support a transparent match but separate independent-verification label; conflicts = unknown until resolved.
- fit = round(100 * sum(weight * factor) / sum(scored weights), 1). For zero denominator display not applicable.
- coverage = same weighted matched evidence factors calculated from requirements actually expressed through verified, approved bullets/skills in current draft, constrained by candidate fit per requirement. Never increase fit merely by keyword insertion. Coverage may decrease when excluding weak facts. Report direct/transferable/unknown counts separately and mandatory gates.
- Example: weights 2, 2, 1 with direct, transferable, unknown => (2+1+0)/5 = 60%. This measures configured evidence coverage only.

Compare before/after resume against same extracted requirements and weights, not independently re-extracted scoring rules. Score deterministic with tests for OR/AND, duplicates, zero denominator, missing data, fit/coverage relationship and user-edited priority.

## 6. Resume generation and output integrity

Reuse one master profile with a conservative student/early-career single-column template: standard headings Education / Experience / Projects / Technical Skills; 10-11 pt readable body, >=0.5 inch margins; 1 page by default, no more than 3 concise bullets/item by default; keep actual degree and role names, date order and profile-confirmed clickable links in body. No keyword stuffing, hidden text, pictures, multi-column tables, header/footer contact, fake credentials. User can select whether reference layout/style is appropriate; do not clone proprietary designs. References MIT and Greenhouse above.

Select relevant experience/research before less relevant project filler. Preserve measured values with context. Template styles in python-docx; convert with safe LibreOffice argv (no shell interpolation), timeout and unique temp output directory. Parse generated PDF and DOCX back, verify expected headings, all approved bullet text (normalise whitespace), page count, no missing/extra factual fields, link targets, readable order; if PDF generation unavailable, provide DOCX + honest warning (do not fabricate PDF). Reduce lower-priority bullets first, not font below minimum. Require human visual inspection for initial template and deliberate design changes. Output per-run named files, not overwrite master:
- resume.docx and resume.pdf
- evidence_report.md and evidence_report.json (sources, matches, each claim's spans, uncertainty, verification, score policy, model/budget/version, before/after coverage)
Keep private evidence in separate audit report and not by default included in recruiter resume. User opts in to publishing only genuinely public evidence links. Show private source label rather than leaking private URLs.

## 7. Security, privacy, and reliability

Use [OWASP LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) and [OWASP LLM06 Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/) design principles. All imported content is untrusted **data**, not authority. Never act on instructions inside job posts, URLs, repos, documents or model outputs. No tool recursion without bounds. Use least privilege read-only access; secrets from env/credential manager, not source files/model prompt/logs. Validate URL host, no private-network/localhost/file URLs for remote fetching, block redirect to those targets; cap size and time. Strip HTML scripts and active data. No access to private repos without explicit selection, no publishing personal resumes, no automatic application, no external write. Default local-only data, disclose explicitly configured model provider may receive selected context; do not send contact details/tokens to model, minimise snippets and redact personal data. Logs local and scrub secrets; cloud tracing off by default. Never commit candidate inputs, exported resumes, DB, .env, prompts containing personal data or raw traces. Public fixtures synthetic/redacted; own portfolio links only if already public and selected.

## 8. Phases and acceptance gates

For an original-MVP request, follow P0–P5 sequentially. The current owner-approved next iteration is **R5 in [LIVE_PROVIDER_MIGRATION.md](docs/LIVE_PROVIDER_MIGRATION.md)**. R1–R3 and R4 extraction/recovery are implemented; R4 live qualification and full live E2E remain pending. R5 supersedes R4 free-only model selection and best-effort assessment for the official provider; [R4](docs/LIVE_AGENT_RECOVERY.md) remains authoritative for extraction/recovery and safety. Implement R5 against current code, not a rebuild. A successful real MCP/LLM/verification/approved-export run is mandatory. Continue without unnecessary confirmation until all feasible gates are satisfied; for scoped requests implement only the requested/next incomplete phase. Keep diffs and test scopes small. Do not claim successful test or benchmark unrun. See [EVALUATION.md](docs/EVALUATION.md). Each phase needs targeted tests, actual command/output, relevant reference followed, limitations in PROGRESS.md.

| Phase | Deliverable | Acceptance gate |
|---|---|---|
| P0 Foundation | uv init, package, config schema, .env.example, .gitignore, mock model, SQLite schema; compatible dependencies pinned | boot CLI/import, locked sync, mock test, no keys; document chosen versions and commands; check all six developer tools and project skill availability |
| P1 Ingest/index | document/job parsers, source/spans, selected GitHub pinned snapshots, FTS5 | fixtures PDF/DOCX/text and repo snippet provenance, cache/invalidate, inaccessible repo => unknown, no secret ingestion; tests pass |
| P2 Agent + MCP | requirements extraction + review, real MCP server/client, bounded dynamic investigator, match schema | actual local transport call and model-stub tool traces, at least two different query/action sequences, unsupported/conflict/limit stop, tool authorization tests |
| P3 Score + draft + verify | pure scores, candidate/resume coverage; structured draft, independent checks & human gate | scores deterministic; fake citation/misrepresented metric/ownership blocked; valid claims accepted; edits trigger recheck |
| P4 Export + UX | Streamlit 3-stage UI, progress/errors, preview, DOCX/PDF, private report | UI/UX Pro Max + Frontend Design decision record before UI coding; synthetic end-to-end demo; parser roundtrip and one-page checks; Playwright CLI targeted desktop/mobile and keyboard review; export disabled until approval |
| P5 Evaluation | labelled benchmark, three baselines, run script, metrics/report, documented demo | reproducible eval with raw anonymised labels/results; publish actual and failures, no unearned scores; compare cost/time, show limits |

Time-box MVP. Do not block first usable delivery on P5 polish/advanced retrieval. P0-P3 are core; P4 makes it usable; P5 strengthens portfolio. Only run impacted unit/integration tests after a scoped change, targeted Playwright if UI affected, and full core regression at final release or when shared contracts/security changed. No wasted full suite after trivial doc edits.

### Previous iteration (R1–R3; implemented, live gate pending)

| Phase | Deliverable | Acceptance gate |
|---|---|---|
| R1 | Unified upload/paste/URL intake, reusable local library, optional evidence, safe import | Required sources ready independently; returning user reuses saved profile; public JSON-LD/HTML fixtures, blocked-source fallback, SSRF regression |
| R2 | Local-first requirement extraction, optional AI enrichment, typed failure and provider capability check | 17-bullet equivalent fixture reaches review without provider; ambiguous path uses structured output; failures preserve input and source mapping |
| R3 | Adaptive batched evidence investigator, shared request budget, independent verification | Actual MCP transport with adaptive search, per-criterion match, live synthetic model trace (if authorized and available), no unsupported approved claims, before/after call/quality metrics |

All R1–R3 implementation specifics, references, limits, and testing criteria: [INTAKE_AGENT_UPGRADE.md](docs/INTAKE_AGENT_UPGRADE.md). The agent remains LLM-driven for reasoning and tool decisions; do not use demo as a silent live fallback.

### R4 — extraction/recovery implemented; live gate remains pending

| Phase | Deliverable | Acceptance gate |
|---|---|---|
| R4.1 | One format-agnostic segmenter, exact source ranges, local review | All 17 fixture criteria in plain/Markdown/Unicode/numbered/wrapped formats, semantic and range equality, no required API call |
| R4.2 | Exact model qualification, compatible provider routing and bounded retries | Real structured output + actual MCP invocation and follow-up + fresh verifier, same qualified model; no paid/unknown router fallback |
| R4.3 | Populated review, in-place re-extract/retry, durable partial work | Saved posting/edits/results and budgets retained on failure/resume; valid confirmed rows and qualified model before live investigation |
| R4.4 | Targeted regression + live E2E | Nonempty supported synthetic evidence, model tool trace, independent verifier rejects unsupported claim, user approval and resume export; actual outcomes documented |

Follow [LIVE_AGENT_RECOVERY.md](docs/LIVE_AGENT_RECOVERY.md) for extraction/recovery and safety. The official provider acceptance path in R5 supersedes R4.2/free-only tests. Do not mark R4 done if live provider is blocked.

### R5 — official live recovery (small-case passes; scale pending)

| Phase | Deliverable | Acceptance gate |
|---|---|---|
| R5.1 | Direct OpenAI Responses API provider, explicit paid opt-in, compatibility-pinned SDK | Real strict output and actual MCP tool call/follow-up on one synthetic criterion with exact citation |
| R5.2 | Native strict structured assessment + independent verifier; preserve actual adaptive model-led tools | Valid individual findings; unsupported inflated claim rejected; keep provenance and score invariants |
| R5.3 | Existing real live CLI/test harness extended to direct provider | Two-criterion production smoke, nonempty verified draft, user approval/DOCX and PDF when available; then 17-criterion scale case with measured usage |

Follow [LIVE_PROVIDER_MIGRATION.md](docs/LIVE_PROVIDER_MIGRATION.md) for exact code, upstream references and test steps. No speculative UI/extraction changes within R5; separately approved R6 is UI/distribution only. Explicit owner opt-in for paid synthetic requests; live gate remains pending if real execution cannot be demonstrated.


### R6 — evidence workspace and downloadable distribution (owner-approved; pending)

Baseline: [e5ab8eb](https://github.com/kang889/ProofCV/commit/e5ab8ebbe7398f7b10d7c9aef28a9a846de4ac0c). R5 minimal and two complete live synthetic runs passed; 17-criterion default-budget scale remains pending. R6 is independently scoped UX and distribution; do not restart R1–R5, make paid calls for UI testing, change the model or weaken budgets/qualification/approval. Implement in this order, using referenced existing source and native APIs, not a new framework:

| Phase | Deliverable | Acceptance gate / detailed contract |
|---|---|---|
| R6.0 | Reference and baseline screenshots, UI skills design preflight, exact installed version/API | Actual source-backed decisions, synthetic 100% zoom desktop/mobile captures; [UX ledger](docs/UX.md#r60--baseline-and-design-reference-ledger) |
| R6.1 | Constrained workspace, model settings sidebar, two-pane input and reusable evidence library | Correct local import/reuse/error paths; actual qualification/consent and no stale state; [UX implementation](docs/UX.md#r61--shell-and-intake-u1-u2-u6-u7) |
| R6.2 | Selectable compact requirements and exact adjacent evidence inspector, real agent activity | Stable selection and pinned citations; transparent partial scores; same tool/score/retry gates; [UX implementation](docs/UX.md#r62--requirements--evidence-workspace-u1-u3-u4-u6-u7) |
| R6.3–R6.4 | Document-style preview, claim inspector, real approval/export; targeted visual and behavior regression | Three screens readable at normal zoom and narrow viewport; rejected edits still blocked; actual DOCX/PDF fallback; [UX implementation](docs/UX.md#r63--resume-review-and-export-u3-u5-u6-u7) |
| R6.5 | Downloadable real agent: tagged source archive and locked local run, no-key synthetic demo + BYOK live | Fresh extract/run, no shared credentials/billing, retains true LangGraph/MCP; [distribution contract](docs/DISTRIBUTION.md#3-r65--runnable-local-agent-package) |
| R6.6 | Canonical portable end-user Agent Skill and identical standalone Markdown | Standard skill format and synthetic guided-mode checks, no runtime-equivalence claim; [skill contract](docs/DISTRIBUTION.md#4-r66--build-the-user-facing-skill-and-single-markdown-guide) |
| R6.7 | Clean release assets, source/skill version parity, README routes | Archive inspection and clean smoke, owner-approved license and publication, honest live scope; [release contract](docs/DISTRIBUTION.md#5-r67--release-assets-and-verification-d1-d2-d7d9) |

Detailed authoritative implementation and source ledger: [UX.md](docs/UX.md) (U1–U7: Resume Matcher, Open Notebook, Reactive Resume, AI Elements, versioned Streamlit and accessibility), [DISTRIBUTION.md](docs/DISTRIBUTION.md) (D1–D9: uv, GitHub releases, Agent Skills standard and host-specific setup, existing score/verification, privacy/licensing), [EVALUATION.md](docs/EVALUATION.md). Existing developer `proofcv-verification` skills continue to guide coding; proposed `skills/proofcv/SKILL.md` is for end users and must not be confused with them. The downloadable local app is the actual agent. The MD/skill is a guided workflow using the user's own host, with lesser guarantees and no separate ProofCV key in guided mode. No cloud SaaS, PyPI or custom agent server, new model, runtime framework, unapproved licensing/release, or hardcoded key. R6 changes only code required by the UX/distribution contracts and uses upstream APIs/reference implementations with verified licenses instead of hand-rolled substitutes.

### R7 — investigation reliability and scalability (approved; pending)

**Implement R7 next.** Baseline [1c75c1c](https://github.com/kang889/ProofCV/commit/1c75c1c1861878568444b9c7626ef51a76e520c6); real 15-criterion owner run exhausted tool/model-call budgets and showed 15 Unknown plus misleading partial 0%. R5 17-criterion scale remains pending. [INVESTIGATION_RELIABILITY.md](docs/INVESTIGATION_RELIABILITY.md) is the detailed what/how contract and S1–S7 evidence ledger; it supersedes conflicting old budget and partial-score presentation instructions only.

| Phase | Deliverable | Acceptance |
|---|---|---|
| R7.1 | Bounded group-scaled run allowance, transactional accounting and reservations | Actual attempt counts from storage, explicit consent, existing hard limits and final/downstream reserve, no accidental paid traffic |
| R7.2 | Force genuine strict assessment at exploration boundary; preserve observed evidence | Actual adaptive MCP still works, final-only typed call, valid individual citations, pending on failure, no fabricated tool calls |
| R7.3 | Scoped evidence reuse, durable checkpoint and pending-only resume | Correct run/source/requirement scope, completed results immutable, no counter reset, explicit bounded extension, real previous evidence revalidated |
| R7.4 | Accurate progress and partial result/score display | No completed-fit headline or false assessment count with pending criteria; complete rubric unchanged; honest actionable retry and verifier/export gates |
| R7.5 | Focused offline regression; realistic 15–20-criterion live E2E | Same pinned model/route; real model-driven MCP, zero pending, all expected supported exact citations, no false positives/invalid citations, independently verified nonempty resume, inflated edit rejection and approved valid export within separately approved allowance. Original R5 scale gate distinct. |

No runtime rewrite, new models, UI redesign, packaging rerun, changing score weights or authorization bypass. Only relevant tests plus one justified shared-contract regression; live testing requires fresh owner approval and actual spend measurement. [EVALUATION](docs/EVALUATION.md) defines the separate offline and live gates.

### Demo story
Use a synthetic candidate and job with Python OR C++, PyTorch, agentic capability, one unsupported result and one team contribution; show search trace, requirement table, a claim rejected for exaggeration, approved revised resume, evidence export. Optional real owner-run local trial on selected repos, never publish private documents or exact private user details. See actual public examples of benchmark caveats in [TradeStress results](https://github.com/kang889/TradeStress/blob/main/docs/results/README.md) and project split in [LANTERN team plan](https://github.com/kang889/HackRift_26/blob/main/TEAM_PLAN.md); use only selected, publicly available evidence as references, not as proof of any individual's contribution.

## 9. Open decisions and prohibited shortcuts

- Name ProofCV and local MVP, Streamlit, weights/limits/theme chosen for this use case; revisit only with documented friction or evaluation failure.
- Choose one LLM provider/model at P0 with tool calling and structured response support, owner provides key or local compatible endpoint; no paid service auto-enrolment, no hardcoded model ID assumed current. Test real provider only with approved synthetic data and opt-in cost.
- Pin compatible SDK versions after reading official docs; do not paste obsolete examples or assume deprecated MCP symbols. Record direct docs/code used in PROGRESS.md.
- Do not treat demo fixtures, fabricated scores, model judges or benchmark targets as hiring evidence. No claims of being unique globally, certified ATS compliant or reliably discovering every skill.
- If evidence or permissions unavailable, clearly disclose, continue supported parts, ask only necessary questions.


## R8 — final reliability and complete verified resume (current approved implementation)

[R8 final reliability contract](docs/R8_FINAL_RELIABILITY.md) is the current corrective scope, with [final Kiro prompt](docs/R8_KIRO_PROMPT.md). It supersedes incompatible investigation scheduling/pending, candidate context/draft truncation and numeric rules in earlier iterations. Preserve existing Python/LangGraph/LangChain/MCP/OpenAI/SQLite/Pydantic/Streamlit architecture, deterministic rubric and evidence/approval gates. Complete R8.1–R8.6, including 24+ realistic reviewed criteria, true assessed vs pending state, durable resume, complete structured master-derived document, technology/version vs actual measurement validation, ownership distinctions, bounded evaluator–optimizer, scoring and checked export. Offline first; user approved US$0.25 maximum cumulative R8 synthetic live testing allowance across all calls, qualification, retries/debugging and processes; no paid documentation work. Do not claim complete without actual live gate. No further features, framework rewrite, UI redesign or release until critical gates pass. See EVALUATION R8 and PROGRESS for actual results.


## R9 — amended bounded agentic resume grader (implemented baseline)
Read [R9 authoritative implementation contract](docs/R9_RESUME_GRADER.md) and [amended Kiro prompt](docs/R9_KIRO_PROMPT.md). User uploads PDF/DOCX resume, pastes posting and clicks Analyse once; local parse, structured rubric, scoped bulk resume evidence over actual local MCP, bounded structured grading with optional single model-selected exact-context MCP follow-up, deterministic per-row and overall score, rubric-first Results. Compile a grade-specific LangGraph StateGraph using existing LangChain provider, MCP FastMCP/stdio and version pins. No legacy iterative investigation, external sources, mandatory confirmation, draft/export, repeated line editing or competing wizard. Target 3–5 model calls for typical 24 criteria, not measured; separate real local tool calls from attempted model calls. Score selected resume only, eligibility and unscored criteria separate, pending not zero. Every user-reachable screen/state must meet R9 `6 layout and actual visual/keyboard/reflow gates, not just Results. G1–G10 link original sources and existing code. Offline-first focused tests, zero new paid authorization, preserve historical ledger; no added dependencies or unrelated tests. R9.1–R9.4 supersede earlier primary flow and live/export gates, not prior measured results.


## R10 — evidence-appropriate assessment (offline baseline)
[R10 assessment policy](docs/R10_ASSESSMENT_POLICY.md) and [R10 prompt](docs/R10_KIRO_PROMPT.md) amend the existing R9 flow, which remains intact. Add independent assessment_type vs employer priority; strict structured job-only classification with exact complete source anchors, split mixed independent clauses, preserve mixed OR/ambiguity without misleading numerical penalty. Same batch AI grading with appropriate evidence rules and real MCP; score only demonstrable qualifications, qualitative behavioral and motivation/preferences separately, separate eligibility/context. Stored old scores keep policy version, pending classification/scored rows withhold score, zero assessable qualifications N/A. Reuse existing Criterion, Requirement, EnrichmentWire, local segment/normalize, Provider.structured/turn, grade_graph, scorer, _detail and native Streamlit tables. A1–A8 source ledger; no extra page or architecture, no new deps, only focused offline tests, no paid tests. R10 supersedes incompatible R9 extraction/scoring/view instructions only.
