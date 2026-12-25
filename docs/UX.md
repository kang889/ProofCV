# ProofCV UX and interface contract

## Design goal

A restrained editor and evidence-review instrument, not an AI-themed marketing dashboard. Target user: a technical student applying for several roles who wants to reach an understandable report and safe submission-ready resume with minimal effort. The primary goal is correct evidence-backed review, not making a score look impressive.

Current R1–R3 intake redesign is approved but pending; [INTAKE_AGENT_UPGRADE.md](INTAKE_AGENT_UPGRADE.md) is the detailed implementation contract. Keep the existing visual system and review screens; this is a usability upgrade, not a new theme.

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

## R4 recovery UX (approved, pending)

Follow [R4.3](LIVE_AGENT_RECOVERY.md#r43--recovery-ui-and-saved-state) before modifying review controls. The current blank requirements editor after a timeout is a known failure, not a completed analysis. Render saved source candidates and real counts immediately, separate optional ambiguous AI enrichment from offline review, expose re-extract/retry from the same saved posting, and gate live investigation on nonempty valid confirmed rows and a qualified model. Preserve edits/results through rerun, and resume only pending work. Reuse the three-step layout and native controls; do not add another wizard. Design references and concrete browser gates are in R4.
