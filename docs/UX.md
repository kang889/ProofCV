# ProofCV UX and interface contract

## Design goal

A restrained editor and evidence-review instrument, not an AI-themed marketing dashboard. Target user: a technical student applying for several roles who wants to reach an understandable report and safe submission-ready resume with minimal effort. The primary goal is correct evidence-backed review, not making a score look impressive.

Design decisions use:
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

One workbench, three steps: Profile | Analyse | Review & export. Persistent local run/session state so Back/Change does not lose input. One primary action per step; no unnecessary login/signup.

### 1. Profile / evidence library

```text
ProofCV                         Profile • Analyse • Review
Profile
Master resume     [Upload DOCX / PDF / TXT]  imported / edit
Portfolio         [Paste URL or text]        optional
Repositories      [owner/repo] [Add]         read-only
Supporting docs   [Upload]                   optional
Source status     4 available • 1 needs attention
                  [Save profile and continue]
```

Use st.form for discrete inputs/save, supported st.file_uploader, type and size validation; pasted text fallback if PDF fails. Contact/education fields stored separately; don't send unnecessary PII to model. Actual source name/snapshot status, not generic success badge. Distinguish unavailable/stale/unsupported/no evidence. Remove/refresh; changed source invalidates assessment. Reference resume style only, not another person's facts.

### 2. Analyse job

```text
Ensign · AI Engineer        [Change job]
Job description [paste text]  [Extract requirements]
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

Click requirement: show posting excerpt, priority, numerator/denominator/rationale, exact snippet, source type and commit/path/page/line or local locator, ownership caveat, safe link. Compact table, not a decorative card for every criterion. Filter category/status. Distinguish no evidence from unavailable. Useful completed-requirements progress, expandable investigation tool trace (not raw chain of thought, not sensitive prompts). Safe cancel/stop at budget, retry; clearly label mock/demo mode. Honest wait/error states.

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

- New profile → confirm requirements → investigate → review/remove rejected claim → approve → download. Keyboard and mouse. Actual progress, empty/failure/stale states, no dead controls.
- Synthetic usability test with 3–5 peers if available: find missing skill, open evidence, reject inflated statement, export without help. Record task completion/help/time and friction, not invented results. Optional target >=80% task success in small pilot; not certified usability.
- 1440×900 desktop and ~390×844 mobile, 200% zoom/reflow, focus/tab order, meaningful labels, no overlaps/clipping, all statuses understandable without color. Native errors related to fields.
- Capture screenshots of three steps with synthetic data only; inspect visually with Playwright CLI plus targeted accessible selectors. No unnecessary full browser suite for docs-only edit.
- Resume PDF inspect full page at actual size: >=10pt and >=0.5 inch margins, parsed text/order and links; layout polish cannot change evidence constraints.
