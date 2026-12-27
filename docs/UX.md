# ProofCV UX and interface contract

## R11 screens

**Target, not shipped.** Use [MVP P0–P6](R11_MVP.md), [Streamlit and accessibility sources](R11_SOURCES.md) and [test cases](EVALUATION.md#r11-acceptance). Keep two screens, plain English and one obvious next action per state. The job rubric is always the first result. A candidate can stop there.

### Inputs

1. Upload one PDF, DOCX or TXT. Show file name, replace/remove and a collapsed local text preview. Empty, corrupt or scanned? Explain the problem beside the field and offer a text file or searchable document. Do not grade empty text.
2. Paste one job posting. Indicate the 20,000-character limit. Keep valid values on failure. Explain that edits start a new analysis. One primary **Analyse resume** button.
3. Collapsed **Add supporting work (optional)**. Offer the same control after grading. Show the exact proposed scope, public repositories/pages, selection and removal. Explain what is fetched, stored locally and sent to the configured provider. Confirm before access. Loading repository names does not select their content. No surprise external requests. If skipped, skip source lookup.
4. Keep model settings secondary. Show demo vs live and any blocking reason with a recovery action. Correct the sidebar and upload help as well as Results. Do not promise that only resume text leaves the device. Show real stages as work completes. Say how much remains when known. Never show “complete” on partial extraction.

### Results, in reading order

| What the candidate sees | Behavior |
|---|---|
| Role and original resume match | Show earned / possible, percentage and count of scored qualifications. One sentence explains that this measures what the document shows. Show pending count + retry instead of a partial percentage. For N/A explain why. |
| Qualifications | One table with full requirement, priority, assessment, earned / possible. Required and preferred filters change visibility only. No selection checkboxes suggesting acceptance. Make long text readable without hover. |
| One selected detail | Show the job quote, what was found, a short reason, exact resume excerpt with location or missing part, and one relevant action. Do not repeat identical text, internal IDs, filenames on every line, raw traces or model verdict dumps. |
| Other things the employer asks for | Group behaviors, preferences and eligibility with counts. Label these “Outside the score”. Show duties separately. Reuse the same detail view. “No example shown” or “Not stated” never means the applicant lacks a trait. |
| Improve this resume | Optional **Find evidence** action for gaps. If already authorised at intake, show the baseline first and consume that event once. State what was checked, what was skipped and what failed. Distinguish unavailable evidence from a completed search with no support. |
| Review changes | Show one compact original → suggested bullet at a time, the matching requirement, why it helps, expandable evidence and provenance. Ask one specific question when needed, with **Answer** and **Skip**. No preselection. Offer **Accept**, **Edit and recheck**, **Decline**. Explain any block beside the text. Do not show predicted points. |
| Preview and approve | Show all sections and contact details in document order. Highlight changed and omitted text. Require resolution of unmapped blocks. **Approve this version** is separate from choosing suggestions. Show why approval is unavailable and how to resolve it. |
| Download and compare | Offer checked DOCX, optional checked PDF and any layout warning. Show actual original → revised points by requirement and total percentage-point change. Keep the original visible if comparison fails. Offer retry without regenerating the file. End with one optional practice task per unresolved skill, clearly outside the document. |

**Selection and recovery.** In `ui/results.py::_r10_sections` replace the first-nonempty `picked[0]` behavior. Maintain one active canonical requirement ID scoped to run and revision. Resolve row indices against the exact displayed sequence. On selection update the active ID and clear stale selections via new widget keys where needed. Changing filters must never show another row's evidence. Provide a labelled native selector and wrapped text alternative for keyboard and narrow viewports. Use form submission events for edits. Persist decisions in SQLite, never in selection state alone. Refresh, sorting, expanding a source or downloading must not incur another model call.

**Example copy.** For “Comfortable working in a startup” show “Not stated · Outside the score”. Prior project work alone cannot establish comfort. For SQL where only a Supabase dependency was found, show “The project uses Supabase. Did you personally write any SQL queries? You can skip this.” An answer stays labelled as the candidate's account.

**Rendered gate.** At 1440×900, 390×844 and 320 CSS px, inspect both screens, optional inputs, pending, error, review, edit, approval and comparison. Stack content, avoid page-level sideways scrolling and clipped text, use visible labels and focus, and provide textual statuses independent of color. Check tab order, keyboard selection, form errors, long job clauses, long links, zoom and single-column reading order. Keep technical run details collapsed and redacted.

## Earlier guidance

The following sections record earlier versions. Use only compatible details. [R11](R11_MVP.md) takes precedence.

## Design goal

A restrained editor and evidence-review instrument, not an AI-themed marketing dashboard. Target user: a technical student applying for several roles who wants to reach an understandable report and safe submission-ready resume with minimal effort. The primary goal is correct evidence-backed review, not making a score look impressive.

R1–R3 intake and R4 recovery are implemented; R5 official-provider minimal and two-criterion live gates have passed, while the 17-criterion scale gate remains open (see [PROGRESS](../PROGRESS.md)). **R6 workspace implementation is present, visual/browser release gates remain open. R7 reliability is now the priority**; see [R7](INVESTIGATION_RELIABILITY.md). The existing R1–R5 state, recovery and approval contracts are mandatory. The R6 section supersedes older screen sketches where they conflict; it does not authorize rebuilding the workflow. Distribution is specified separately in [DISTRIBUTION.md](DISTRIBUTION.md).

**R10 amends the implemented R9 primary interface; refer to R10 `6 and R9 baseline readability gates for every reachable screen/state.** Historical R6–R8 approval/control layouts do not constrain the new primary grader.

Design decisions use:
- [NN/G Progressive Disclosure](https://www.nngroup.com/articles/progressive-disclosure/) and [GOV.UK question pages](https://design-system.service.gov.uk/patterns/question-pages/) — expose essential inputs, ask only needed information, optional advanced details.
- [W3C WCAG 2.2 Redundant Entry](https://www.w3.org/WAI/WCAG22/Understanding/redundant-entry) — reusable saved profile and prefilled confirmations.
- [GOV.UK file upload](https://design-system.service.gov.uk/components/file-upload/), [error messages](https://design-system.service.gov.uk/components/error-message/) and [Streamlit session state](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state) — visible alternate input methods, actionable per-source feedback and persistent draft/library.
- [GOV.UK Check Answers](https://design-system.service.gov.uk/patterns/check-answers/) — users can review and change information before committing a document.
- [GOV.UK Error Summary](https://design-system.service.gov.uk/components/error-summary/) — clear, actionable errors; errors beside the affected field.
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/) — keyboard access, focus visibility, 4.5:1 normal text contrast, labels, reflow, no color-only statuses.
- [Streamlit theme](https://docs.streamlit.io/develop/concepts/configuration/theming), [file uploader](https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader), [download button](https://docs.streamlit.io/develop/api-reference/widgets/st.download_button) — supported APIs instead of fragile hacks.
- [MIT resumes](https://capd.mit.edu/resources/resumes/) and [Greenhouse resume parsing](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse) — ordinary, crisp professional resume.
- [Anthropic frontend-design skill](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md) — intentional product-specific aesthetic, avoid generic templates; read terms before reusing, do not vendor third-party skill. Required development guidance with UI/UX Pro Max where relevant, not a runtime dependency or visual clone.
- [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/README.md) — interaction patterns, typography, hierarchy, accessibility and design-system recommendations. Use together with Frontend Design, critically evaluate its suggestions against the actual three review tasks and WCAG; no generic styling or invented visual evidence.

**P4 design preflight:** consult both installed skills before UI coding. Write a short coherent design decision note in PROGRESS.md: target user/tasks; navigation; layout and responsive behavior; palette/type/spacing/status tokens; accessibility/error/review interactions; concrete guidance adopted or rejected and why. UX.md is authoritative, not a skill's generated template. If a skill is missing report and ask the owner for setup; do not falsely claim use. After implementation use Playwright CLI actual screenshots/snapshots and targeted user journeys to check decisions. No need for graphs/illustrations or a marketing surface.

## Visual system (project choices; validate in usability tests)

- Direction: white-paper research desk/editor. Neutral canvas, near-black typography, one restrained deep teal accent. No neon gradients, glassmorphism, glowing borders, illustrations, AI robot icon, gratuitous hero or landing page.
- Suggested theme: canvas #F5F6F4, panel #FFFFFF, text #18201F, muted #52605D, rule #DADFDB, primary #0B6258. Status supported #14633F, attention #8C5315, rejected #A12628 + explicit words; validate contrast in all states.
- Native system UI font (16 px body where configurable), restrained headings. Resume preview uses serif if selected, independently of app style. Comfortable 8/16/24/32px spacing; thin dividers and aligned tables, minimal cards.
- No decorative badges, giant numbers, redundant headings or explanations. Each displayed number explains its denominator and meaning; no false precision or employer score claims. Use "Direct", "Transferable", "Not found", "Unknown", "Conflict". Avoid dashboard charts unless answering a clear question.
- Content max readable width ~1120–1280px desktop; on mobile stack sections, wrap or locally scroll wide tables, no whole-page horizontal overflow. Theme via .streamlit/config.toml; limited reviewed CSS only if essential. No unsafe HTML or fragile random selectors; no generated visual assets required.

## Information architecture

One workbench, three steps: **Inputs | Requirements & evidence | Review & export**. Returning applicants land on Inputs with a reusable, selected master resume/evidence library and a blank new job. Persistent staged local input and completed run state; one primary action per step; no unnecessary login/signup. Do not show stale result after a failed new intake.

### 1. Inputs / evidence library (R1)

```text
ProofCV                         Inputs • Analyse • Review
Master resume (required)
[Drag/drop or browse PDF / DOCX / TXT] [Paste text]
Saved master resume ready   [Preview / Replace]
Job posting (required)
[Paste job description or its public URL]
[Upload job document instead]
Additional evidence (optional)
[+ Portfolio URL/text] [+ GitHub URL] [+ Files or pasted evidence]
Source name / type / status     [Preview / Retry / Remove]
Detected identity details       [Review or edit]
                              [Analyse application]
```

- Resume and job are the only required source roles. Each supports upload/paste; job additionally accepts public URL. Optional portfolio/GitHub/docs can be added without opening advanced settings; use native multi-upload and clear source roles. Do not ask name/contact/link details already in resume; prefill suggestions locally, request confirmation only where ambiguous and require verified export identity.
- Import independently; one failed item must not wipe others or replace a valid saved resume. Show actual source name, method, provenance, status and specific error/action. File rejected? Offer alternate paste. URL inaccessible? Keep input URL and offer paste/upload, not a false imported status. Show editable imported preview and source excerpt mapping; keep raw snapshot. Do not rely on session state alone for explicitly saved library/inputs; use SQLite staged draft. Do not lose entry on rerun/back/retry. Refresh changes invalidate downstream run. Reference resume stays style-only.
- Single primary action Analyse application after readable master + job; opens extracted requirements for explicit confirmation, no automatic live agent invocation before approval. If local extraction succeeded but provider unavailable, clearly label editable local results and allow provider repair/retry; never silently enter demo. Selected redacted evidence sent to model only during explicitly initiated AI phases. Optional advanced settings for identity/ownership confirmation, reference style, fonts, refresh and provider status. Keep source library selector visible, avoid an extra Profile wizard.
- Use existing native Streamlit layout, st.file_uploader, st.text_area, staged per-source actions and local persistence; follow [intake implementation details](INTAKE_AGENT_UPGRADE.md#r1--one-workbench-intake-reusable-evidence-library). Avoid fake controls; preserve keyboard labels, focus, readable error text, type/size help and mobile reflow. 

### 2. Analyse job

```text
Ensign · AI Engineer        [Change job]
Imported job preview (source + extraction method)  [Change input]
Requirements: local extraction / AI enrichment / incomplete (actual status)
Eligibility: 1 unknown • verify
Requirements to confirm (editable category/group)
  Python OR C++     Required       [Change]
  ML workflow       Required       [Change]
  LangGraph         Preferred/ambiguous [Change]
                          [Confirm and investigate]
Candidate fit: 66.7%  (weighted evidenced coverage; example, not ATS probability)
Requirement | Status | Evidence | Gap
Python/C++ | Direct | 3 sources | —
Agentic AI | Transferable | 2 sources | no implemented agent
MCP | Unknown | unavailable | confirm/access
[Expand evidence] [Filter missing/unknown] [Generate resume]
```

Click requirement: show posting excerpt, priority, numerator/denominator/rationale, exact snippet, source type and commit/path/page/line or local locator, ownership caveat, safe link. Compact table, not a decorative card for every criterion. Filter category/status. Distinguish no evidence from unavailable. Useful completed-requirements progress with actual provider/model-attempt budget, expandable adaptive investigation tool trace (not raw chain of thought, not sensitive prompts). Safe cancel/stop at budget, retry; clearly label mock/demo mode. Honest wait/error states.

### 3. Review & export

```text
Review resume             [Original | Proposed]
Coverage: 52% → 76%        (same rubric, illustration)
Draft preview                 Evidence / verification
-------------------           -----------------------
Experience                    Claim 04 | supported
Projects                      Benchmark: local, scope preserved
Skills                        Claim 05 | needs confirmation
                              [Edit] [Remove] [Confirm]
[Approve verified draft]     [Export DOCX] [Export PDF]
                              [Private evidence report]
```

Desktop preview left, evidence right; mobile stack. Each bullet/skill has status and expandable evidence. Explain rejection/conflict; editing claim triggers recheck. Conflicting/unsupported claim cannot pass export. Explicit approval; download only after approval and rendering. Missing PDF conversion: "DOCX available; PDF conversion unavailable" and fix. Separate private report. GOV.UK review-before-commit pattern, not copying appearance.

## Required functional and visual gates

- First-time upload/paste/URL input → confirm requirements → investigate → review/remove rejected claim → approve → download. Returning user reuses saved resume/evidence with only new job input. Test partial import failure/retry, per-source status, provider unavailable local review, manual fallback and preserved new input. Keyboard and mouse. Actual progress, empty/failure/stale states, no dead controls.
- Synthetic usability test with 3–5 peers if available: import master/job plus optional source, repeat with saved master, recover failed source, find missing skill, inspect evidence trace, reject inflated statement, export without help. Proposed first input <=60 s, repeat <=20 s for ordinary local files/text excluding network/model wait; measure rather than claim. Record task completion/help/time and friction, not invented results. Optional target >=80% task success in small pilot; not certified usability.
- 1440×900 desktop and ~390×844 mobile, 200% zoom/reflow, focus/tab order, meaningful labels, no overlaps/clipping, all statuses understandable without color. Native errors related to fields.
- Capture screenshots of three steps with synthetic data only; inspect visually with Playwright CLI plus targeted accessible selectors. No unnecessary full browser suite for docs-only edit.
- Resume PDF inspect full page at actual size: >=10pt and >=0.5 inch margins, parsed text/order and links; layout polish cannot change evidence constraints.

## R4 recovery UX (implemented; retain)

Follow [R4.3](LIVE_AGENT_RECOVERY.md#r43--recovery-ui-and-saved-state) before modifying review controls. The earlier blank requirements editor after a timeout was a known failure, not a completed analysis; preserve the shipped local-first extraction and recovery fix. Render saved source candidates and real counts immediately, separate optional ambiguous AI enrichment from offline review, expose re-extract/retry from the same saved posting, and gate live investigation on nonempty valid confirmed rows and a qualified model. Preserve edits/results through rerun, and resume only pending work. Reuse the three-step layout and native controls; do not add another wizard. Design references and concrete browser gates are in R4.


## R6 — Evidence-investigation workspace (approved, pending)

### R6.0 — Baseline and design reference ledger

Reviewed baseline: [e5ab8eb — live GPT](https://github.com/kang889/ProofCV/commit/e5ab8ebbe7398f7b10d7c9aef28a9a846de4ac0c) and the owner's screenshots (25% browser zoom; do not infer actual font size from those screenshots). The code confirms `app.py` uses `layout="wide"` and horizontal stage radio; `intake.py` stacks full-width input and evidence widgets; `provider.py:model_status` is duplicated in input/review; `views.py:analyse_view` uses a wide table followed by a separate selector and collapsed trace. `review_view` already has two columns: improve it, do not reinvent it. Existing theme already has appropriate muted teal and neutrals. Capture the actual current app at 100% with synthetic data before refactoring; record screenshot observations, not invented usability statistics.

| ID | Observed upstream pattern (reference, not a visual clone) | Specific ProofCV change / implementation source |
|---|---|---|
| U1 | [Resume Matcher README and source](https://github.com/srbhr/Resume-Matcher) — reusable master, job-specific targeting, JD comparison and highlighted matches | Keep master saved. Use a single job input and two-pane requirements/evidence review, not its ATS formula. [Existing intake](../src/proofcv/ui/intake.py), [Streamlit columns 1.55](https://docs.streamlit.io/1.55.0/develop/api-reference/layout/st.columns). |
| U2 | [Open Notebook source wizard](https://github.com/lfnovo/open-notebook/blob/main/docs/3-USER-GUIDE/adding-sources.md) — URL, file, text choices; [workspace overview](https://github.com/lfnovo/open-notebook/blob/main/docs/3-USER-GUIDE/interface-overview.md) — sources and settings separate from work | Consolidate input alternatives and evidence library; provider configuration in one sidebar, not duplicate main-page sections. Reuse [intake](../src/proofcv/ingest/intake.py) and [provider UI](../src/proofcv/ui/provider.py), [sidebar API](https://docs.streamlit.io/develop/api-reference/layout/st.sidebar), [file uploader](https://docs.streamlit.io/1.55.0/develop/api-reference/widgets/st.file_uploader). |
| U3 | [Open Notebook citations](https://github.com/lfnovo/open-notebook/blob/main/docs/3-USER-GUIDE/citations.md) — click an answer reference to inspect underlying sources; their citations are item-level | ProofCV already has exact spans, so expose source, locator, excerpt and caveats beside selected requirement. Reuse `evidence_box` / [read_span](../src/proofcv/evidence/index.py), [dataframe selection 1.55](https://docs.streamlit.io/1.55.0/develop/api-reference/data/st.dataframe), existing immutable IDs. No new retrieval system. |
| U4 | [AI Elements tool component](https://elements.ai-sdk.dev/components/tool) ([source repo](https://github.com/vercel/ai-elements)) — pending/running/completed/error, collapsible tool details | Reveal actual stage progress, actual tool name/returned span count, duration and stop/error from `Run.trace` and existing [investigate callback](../src/proofcv/workflow/graph.py); [status 1.55](https://docs.streamlit.io/1.55.0/develop/api-reference/status/st.status) + [progress](https://docs.streamlit.io/1.55.0/develop/api-reference/status/st.progress). No React/AI Elements dependency or simulated reasoning. |
| U5 | [Reactive Resume editor](https://docs.rxresu.me/getting-started) ([source repo](https://github.com/reactive-resume/reactive-resume)) — content/preview next to editing; [GOV.UK check answers](https://design-system.service.gov.uk/patterns/check-answers/) — review before commit | Improve existing preview/claim inspector, keep recheck and approval. Use [sections(draft)](../src/proofcv/export/docx.py), [verification](../src/proofcv/workflow/verify.py), [download](https://docs.streamlit.io/1.55.0/develop/api-reference/widgets/st.download_button). |
| U6 | [Streamlit layout best practices](https://docs.streamlit.io/develop/concepts/design/best-practices), [container 1.55](https://docs.streamlit.io/1.55.0/develop/api-reference/layout/st.container), [W3C reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow), [contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) | Constrain working content, use native columns with mobile stack, preserve readable typography, explicit statuses, keyboard and focus. Reuse [.streamlit/config.toml](../.streamlit/config.toml), no arbitrary custom component bundle. |
| U7 | [WCAG redundant entry](https://www.w3.org/WAI/WCAG22/Understanding/redundant-entry), [GOV.UK error summary](https://design-system.service.gov.uk/components/error-summary/) | Retain persisted draft/source reuse, show errors adjacent to source or blocked action and recovery without retyping. [Current storage](../src/proofcv/storage.py), [R4 recovery](LIVE_AGENT_RECOVERY.md). |

These are architecture and interaction references, not evidence of improved conversion or permission to copy proprietary screens, logos, visual assets or third-party code wholesale. Reuse existing ProofCV functions and the installed native components first. If literal upstream code is necessary, verify the exact revision/API and license, retain notices, record file/link and why; don't hand-roll equivalents of documented components. The 1120–1280px working width, column ratios and restrained palette are project-specific design hypotheses, not external usability guarantees. Validate with U6 and targeted Playwright. No new runtime dependencies or image assets.

### R6.1 — Shell and intake (U1, U2, U6, U7)

Modify [ui/app.py](../src/proofcv/ui/app.py), [ui/intake.py](../src/proofcv/ui/intake.py), [ui/provider.py](../src/proofcv/ui/provider.py), existing theme. Keep `layout="wide"` as the outer shell; wrap one stage in `st.container(width=1200)` (documented to shrink to parent width) at normal browser zoom. Header = ProofCV, existing three-step navigation and compact textual model mode/status (ready / not tested / unavailable / incompatible / synthetic demo), no marketing copy. Retain current stage keys, `go`, stale-run check, SQLite persistence and valid navigation; do not let a page click trigger model work.

- Centralize `model_status(settings, "workspace")` once per rerun in a collapsible sidebar via `with st.sidebar:`; factor a read-only status summary from existing qualification/fingerprint rules so main stage can show actual status without repeating the full test block. Keep the user-controlled synthetic cost approval checkbox, Test live model, status timestamp, failure and configuration help; require same fingerprint/qualified provider before live evidence proceeds. If provider blocks action, show the reason and where to open settings adjacent to that CTA. Do not add an API-key field, store keys in session state, force paid tests, expose model internals or weaken preflight.
- Desktop: `st.columns([5, 5], gap="large")` inside work area for master resume (left) and target job (right). Left: ready resume name/state with Preview / Replace; additional evidence below; an actionable library list of source name/type/state and Preview / Retry / Remove. Right: existing paste text/URL or upload controls, generous job text area, source preview and optional posting reference; keep explicit import action when needed. Use one clear primary Analyse application below required inputs; optionally collapse nonessential detail, but keep add evidence visible.
- Preserve `remember`, `import_input`, `save_items`, `source_list`, `start_run`, source roles and per-source error behavior; never hide paste/upload recovery for blocked job URLs. Do not replace a valid saved source on failed import; preserve input across reruns/tab switches, keep owner declarations/reference resume style-only. Existing input widgets can be repositioned rather than rebuilt. Keep stable widget IDs; test switch of input method and saved-source re-open.
- Use native labels; desktop panel widths only where they improve readability; stack sections on narrow layouts using supported columns behavior, check actual installed 1.55 at 390px and 320 CSS px. If table cannot fit, allow only its own scrolling or a labelled native compact/list view. No page-wide horizontal scrolling, CSS zoom or browser zoom hacks.

```text
ProofCV                                      Model: Ready
Inputs  →  Requirements & evidence  →  Review & export
Master resume + evidence library   | Job posting
Saved resume · Ready               | Paste text/URL | Upload
Preview / Replace                  | [ readable text area ]
+ Add evidence                     | Preview imported posting
Source list with specific states   |
                              [Analyse application]
```

### R6.2 — Requirements + evidence workspace (U1, U3, U4, U6, U7)

Modify [ui/views.py](../src/proofcv/ui/views.py). Factor small rendering helpers only as needed; continue to call existing `requirements_form`, `recovery_actions`, `save_requirements`, `investigate`, `score_run`, `generate` and `evidence_box`. Do not create a new score, agent or data model.

**Before investigation:** show posting title/source, extraction mode/real count and required/preferred/duties/eligibility breakdown. Use existing `st.data_editor` with criterion/category/priority visible, details toggle for exact posting excerpt, OR/AND, minimum, responsibility score and edits. Excluded/ignored/unclassified acknowledgement and review must remain explicit and reachable; save, then confirm/investigate only when existing review and qualification checks pass. Blank or partial extraction shows repair using saved posting, not a zero fit. No action on opening tab.

**After or during investigation:** compact candidate-fit summary plus weighted numerator/denominator, status counts and separate eligibility. Use `score_run` and `print_fit` data only. Count Direct, Transferable, Not found, Unknown (and separately flagged ownership conflict where present); do not equate pending or no evidence with a missing skill, or count conflict twice as another match status. If there are pending criteria, label partial assessment and actual completed/total with provisional weighted score if already computable; never label it a finished run. No ATS pass probability.

- Desktop `st.columns([3,2], gap="large")`: left compact **selectable** results grid (criterion, status, cited span count), category/status filter and pending rows; right **evidence inspector**. Replace the current redundant Inspect a requirement selectbox with native `st.dataframe(..., on_select="rerun", selection_mode="single-row", hide_index=True)` (supported in 1.55; do not use newer-only selection/default options). Store selected stable requirement ID scoped to run and current filter; map returned row index to the filtered underlying list, not the visual order or text label. Handle empty/no selection, filter/sort changes, stale index and new run safely; test two same-label requirements with different IDs. Auto-inspect first eligible row or preserve current valid selection; provide keyboard-friendly native compact list/selector only if the grid's selection proves inaccessible on a narrow screen, not always a second selector.
- Inspector: show exact job excerpt, category, weight, explicit minimum/alternatives, match status, assessment/rationale, concrete gap, ownership caveat, each cited excerpt, source title, version/locator and privacy, public pinned link where allowed. Reuse `evidence_box` and [read_span](../src/proofcv/evidence/index.py) against the current authorised pinned run. Pending row shows pending reason; absent/revoked span shows unavailable, never invent a quote or display private paths/other run evidence. Do not render source text as raw HTML; text must remain literal data.
- Agent activity: near results, show visible real progress with actual `investigate(..., on_progress=...)` callback and completed/total + pending budget reason. Use `st.status` for running/complete/error and `st.progress` for available counts. For saved results, show a compact summary of completed stages and expandable *Investigation trace*: render actual `Run.trace` action, stop/correction, requirement IDs mapped to labels, returned span IDs/count, error and elapsed seconds when present. Filter/redact existing query/outputs; no raw prompts, API key, reasoning transcript, private file paths, fake animated timeline, fabricated event, or elapsed time guessing. The independent verifier status appears only after actual drafting/verification; do not imply it ran earlier. Use existing trace, store and progress hook, don't add network polling or a second agent.
- One next primary action: Confirm and investigate, Retry incomplete investigation when blocked/recoverable, Generate resume, or Open draft according to actual state. Preserve one-retry/call limits, R5 model identity, partial run recovery and no-success-on-failure. Existing Generate eligibility/partial-result rules stay intact; display limitations explicitly.

```text
Requirements & evidence                         [Review posting]
Candidate fit (weighted evidence) | Direct | Transferable | Unknown / missing
Actual progress: n / n assessed · partial if appropriate     Eligibility
[Filter] Criteria / status / evidence  | Selected criterion and job excerpt
> Python                Direct    2  | Source · locator · ownership
  Docker                Transfer  1  | exact snippet + rationale + gap
  Cloud                 Unknown   0  | [Open pinned public source]
Agent activity: real progress / tool results / recoverable stops
                                 [Generate resume]
```

### R6.3 — Resume review and export (U3, U5, U6, U7)

Refine existing `review_view` and its two columns rather than add editor framework. Use `st.columns([5,4], gap="large")` at desktop; stack on narrow screen. Left: original/proposed switch, readable document-style panel with identity, standard section headings and lines from existing `sections(draft)`. Label as content preview, **not** PDF layout proof; use actual validated PDF download if available. Do not change ATS document font/layout/template just to match the app, do not create fake PDF or extra rendering dependency.

Right: claim review summary with actual Supported / Partial / Rejected / Unknown / Conflict and candidate confirmation count; show unresolved lines first with text, reason, exact span/ownership, recheck/remove/confirm actions, clear line numbering and evidence. Preserve existing `revise`, `attest`, `approve`, `validate_export` logic and approval digest checks. Edits revoke approval; no hidden required confirmations or automatic human approval. Display original vs proposed coverage using existing score and show "Approve to calculate" until approved; no inflated preview metric. Use [GOV.UK check answers](https://design-system.service.gov.uk/patterns/check-answers/) and U5.

Keep confirmed identity accessible, one primary Approve verified draft then Prepare downloads; enable real DOCX / validated PDF buttons only after gates (honest PDF conversion warning). Keep private evidence report visually distinct from resume submission; do not bundle it by default. Reuse [audit export](../src/proofcv/export/audit.py) and cached approval-bound artifacts. All controls functional, no decorative disabled download placeholders except explicit existing blocked state.

### R6.4 — Evidence-backed implementation and acceptance

- Before coding use UI/UX Pro Max + Frontend Design, inspect U1–U7 and installed 1.55 signatures through Context7 or versioned docs; record specific adopted/rejected patterns. Use Graphify source-only if useful to map affected functions/tests; LangChain skills only if relevant to preserving integration boundaries. See [AGENT_TOOLS](AGENT_TOOLS.md). No fresh UI framework or generic AI template, no copied third-party interface. Native widgets and the existing theme first; if required native limitation persists, document with screenshot and ask owner before dependency/architecture change.
- Existing synthetic [workbench](../tests/e2e/workbench.js), [intake](../tests/e2e/intake.js), [recovery](../tests/e2e/recovery.js) and [live-provider UI](../tests/e2e/live_provider.js) fixtures are reference code. Extend only impacted tests, using [Playwright locators](https://playwright.dev/docs/locators) and native accessible roles. Exercise desktop 1440×900 at 100% zoom, 390×844, 320 CSS px/reflow and actual 200% zoom; inspect all three screens and failure/partial states, target no page-wide overflow, 4.5:1 normal text contrast, focus/keyboard, no clipped source/claim, main CTA obvious. If mobile table only works with local scrolling, verify keyboard and compact alternative.
- Assert screenshot/demo labels are synthetic, source click displays the correct exact span after sorting/filtering/reopen, empty/partial extraction survives, provider not-ready/consent gates remain, retry retains data and budget, rejected edit blocks approval, DOCX download valid and PDF unavailable state honest. Compare synthetic same input before/after: exact requirements/matches/score/claim validation and exports must not change. No real resume in screenshots or test data; no new paid requests for visual checks. R5 scale remains a separate release gate.
- Record actual commands, before/after screenshots and traceable source usage in [PROGRESS](../PROGRESS.md). No claims of improved recruiter/ATS outcomes. See [EVALUATION](EVALUATION.md) for exact R6 gates and [DISTRIBUTION](DISTRIBUTION.md) for the download experience.


## R7 correction — progress, fit and recovery (approved, pending)

The owner screenshot and code show the R6 partial rendering bugs; [R7 `6](INVESTIGATION_RELIABILITY.md#6-r74--honest-progress-score-and-next-action) supersedes previous partial-score wording. Render validated completed count separately from placeholders and pending IDs; distinguish genuine assessed Unknown from unassessed Pending; no completed fit percentage for incomplete analysis. Show verified weighted points so far against full possible denominator only with honest provisional label. Reuse existing R6 evidence inspector, model side panel, status container and existing retry/confirmation controls; reflect actual persisted approved budgets and attempt counters, explain whether per-target/total/model cap or provider issue blocked the run. Offer bounded explicit resume only on permissible remaining/approved budget, no auto-restart. Keep complete rubric, qualified provider, verifier, stale-source and human approval unchanged. No further visual redesign or new tabs. Targeted AppTest/Playwright (if installed) with synthetic screenshot-like state as in [R7](INVESTIGATION_RELIABILITY.md).


## R8 — correctness of progress and structured review (approved; pending)

Follow [R8 `2, `5–6](R8_FINAL_RELIABILITY.md). Retain current native three-stage layout and component language. Requirements: reviewed total, true validated assessed count, separate pending/blocked and completed Unknown, actual reason and bounded resume/plan consent visible; no partial fit headline, no draft until complete. Review: structured master-derived Education, Experience, Projects and Skills entries, actual title/org/date/education fields and grouped bullets, original vs proposed, explicit omitted/rejected/ambiguous facts and exact evidence, confirmation and approval; <=3 bullets/entry normally, not per section. Core approval and export must match UI state, with readable checked DOCX and PDF or honest fallback. Use actual new run fields in native controls; no decorative redesign or unrelated features. Existing UX accessibility and targeted AppTest/Playwright rules stay in force.


## R9 — whole-product readability and rubric-first results (baseline)
Follow [R9 `6 exact screen/state matrix](R9_RESUME_GRADER.md#6-r94-rubric-first-ui--replace-rather-than-restyle), G5/G6/G9/G10. Replace the current clutter, not restyle the split draft/claim pane. **Inputs → Results**; upload PDF/DOCX (type, filename, replace), paste posting (label), Analyse once; provider setup only when needed. One simple readable progress region with actual stage and validated counts. Results: one Resume match and points, plain status counts; full-width Requirement | Priority | Assessment | Score rubric (all rows accessible), stable selected detail beneath with exact posting quote, points, reason/gap and resume excerpt/locator. Separate eligibility/unscored; pending dash, no final score while unfinished. Actual MCP/agent activity hidden by default; optional collapsed plain-language process explanation only. No mandatory confirmation, repeated claim forms, optional portfolio, drafting/export or default trace. Native pinned Streamlit 1.55, consistent typography, whitespace, headings, one primary action, plain status words and good contrast. EVERY accessible state: empty/populated inputs, progress, completed/reopened results, partial/retry, parsing/model/MCP errors, empty history and any exposed settings/historical legacy page must be clear, responsive and actionable. Keep accepted inputs/valid grades, nearby error and next step. Remove obsolete primary navigation. Test 1440×900 desktop, 390×844 mobile, 320 CSS px reflow and 200% enlarged text where possible, no page-wide horizontal scroll, accessible keyboard/label/status, readable table or compact fallback and screenshot review of each screen/state. Reference G9 GOV.UK form/error/details and G10 WCAG reflow/contrast/status/keyboard; no unsupported compliance claim. No API calls on sorting, selection, filters or reruns. No new dependencies. R9 governs current UX; older sections retained as history.


## R10 — evidence-appropriate Results (R10 baseline)
Follow [R10 `6](R10_ASSESSMENT_POLICY.md#6-canonical-score-and-results-layout-r103r104) A7 and retained R9 visual gates. One Resume match for demonstrable qualifications only, earned/max/scored count and concise scope. Skills and experience selectable rubric with points; Behavioral competencies and Motivation and working preferences show real qualitative verdicts plus priority, no numeric points; Eligibility and other criteria separate. Required/Preferred filter applies to such criteria, no missing rows; select any group to see exact job quote, rationale/optional suggestion and source-located resume evidence in one compact detail. Unconfirmed personal preference not failed; no required questionnaire, new page or giant cards. Pending classification/scored rows withhold score; qualitative-only pending separately disclosed; no scorable items N/A, not Pending. Older saved scores clearly labelled previous policy. Native pinned Streamlit layout and actual affected desktop/mobile/reflow/keyboard/error checks; no model calls on selection/filter/rerun. No visual overhaul.
