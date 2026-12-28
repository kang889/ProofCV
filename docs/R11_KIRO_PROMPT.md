# ProofCV R11 — Kiro and Codex handoff

**Latest owner-approved implementation task (D1–D5, 2026-12-28).** Source of truth: [BUILD.md](../BUILD.md#r11-completion-amendment--product-dashboard-and-evidence-grounded-skill-development). No new Markdown, paid developer calls, installs or release/publication. This is a handoff for coding agents; not permission for this documentation change to run code or spend.

```text
Implement the approved R11 completion amendment (D1–D5) in BUILD.md
at the latest main. This is an execution task, not a request for another
proposal. Read AGENTS.md and the repo-local proofcv-verification skill
first, then BUILD.md, PROGRESS.md, docs/R11_MVP.md, docs/R11_SOURCES.md,
docs/UX.md (R11 screens), docs/EVALUATION.md (D1–D5 gates),
docs/DEMO.md and docs/AGENT_TOOLS.md. D1–D5 override incompatible
earlier P0–P6/S1–S5 UI, triggers, scope and demo instructions. Preserve
compatible R9/R10 scoring, grade/regrade, privacy and integrity.

Inspect actual checkout and locked versions. Baseline d393d78 still calls
_evidence_controls on Results, gates investigation on a second click, uses
multiple dense dataframes, and practice_task is a static fallback. Do
not treat historical PROGRESS claims as passing acceptance. Keep working
R11 profile/preview/delta fixes. Check existing code and run focused tests.
Follow source-ledger rows for every changed feature and relevant design
skills; no greenfield rewrite, new frameworks, speculative libraries,
copied proprietary design, unapproved installation or extra Markdown.

D1 SINGLE SUBMISSION:
  One intake form: resume, job, optional up to 3 public repo links,
  optional self-reported GitHub handle. Persist selection/status.
  On submit: pin and grade original, then automatically import authorised
  repos and run existing bounded investigator/verified drafting. No
  redundant source import or manual investigation buttons on Results;
  old functions/records may remain, not reachable in main journey.
  Repair completeness, retry, redaction, shared original/evidence/regrade/
  research budget root, actual structured draft verification and state
  invalidation as BUILD specifies. Answer/skip resumes precise pending
  work. Baseline works without repos. Do not fake absent evidence.

D2 PRODUCT UI:
  Two routes Inputs and Results. Results has Assessment | Improve resume |
  Build skills tabs using pinned Streamlit 1.55.0. One prominent original
  score, full readable rubric, actual eligibility warnings (behavior and
  preferences outside score), one canonical detail, evidence-backed
  edit cards and review/approval/export/comparison. Native readable UI,
  original ProofCV identity inspired by Jobscan/Teal (assessment/review)
  and roadmap.sh/Forage (action/learning cards); use UX.md exact hierarchy
  and source links. No cramped grids, duplicated heading, repeated forms,
  oversized debug sidebar, raw logs, third page or new frontend stack.
  Normal desktop/mobile zoom; test actual rendering, keyboard/reflow.
  Tabs/filter/expand/refresh/download cause no paid/HTTP work.

D3 REAL SKILL-GAP RESEARCH:
  Optional one explicit Find projects and resources consent event in
  Build skills. Research after completed evidence outcome; no claim
  of inability from inaccessible or unchecked evidence. Separate from
  original/revised grade and candidate repo index. Model chooses only
  bounded scoped read-only research MCP tools over actual transport:
  search_project_repositories, search_learning_resources, read_public_resource.
  Actual GitHub REST /search/repositories (no token, validated generic
  terms) plus reviewed catalog and bounded safe public read using
  existing HTTPX/github/web adapters. Cite only actual observed IDs.
  No arbitrary model URL, unrestricted crawl, private data/search query,
  fabricated resource/trace, executing downloaded code or fake provider.
  Enforce D3 caps and atomic root reservations; discard stale results.
  Hosted public web_search is optional only if exact configured model and
  locked SDK support, separately approved/costed and verified; do not
  switch provider/model, assume support, or block core GitHub/catalog path.
  Keep demo simulated provider/mock HTTP explicit; real MCP/scorer.

D4 RECOMMENDATIONS:
  At most 3 practical source-backed activities prioritised by real
  unresolved requirement and feasibility. Prefer applicable extension
  of existing selected work, otherwise new original project, credible
  external activity or learning resource. Show precise gap, why, estimated
  or published time, difficulty, prerequisites, tasks, artifact, checks,
  citations and what it cannot establish. Distinguish actual external
  projects from proposed extensions and links not read. No copying
  protected curriculum, no promise of satisfying employer requirement,
  no projected points, no personality/eligibility scoring. Persist separate
  ResearchPlan/observations, never add them as candidate evidence or
  resume text. Completion returns through ordinary proved experience.
  Score/approval/export unchanged by research alone. No relevant resource
  => honest abstention/explicitly unresearched offline idea.

D5 PROVE IT:
  Implement the D1–D5 tests and compatible earlier safety gates.
  A fresh ordinary synthetic file upload + job + selected repos must
  trigger automatic investigation and verified results, with no seeded
  identity/declaration/approval or second import/investigation. Technical
  and nontechnical researched examples via real local MCP and mocked public
  HTTP; verify actual observed resource IDs, scope/PII, failures/429,
  caps, stale/double event, model forgery/injected text and no score mutation.
  Check actual approved DOCX bytes and frozen rubric comparison, including
  unchanged/lower/pending/no changes. Demo expected 2/6 -> 4/6 on SQL
  (+33.3 percentage points), Docker project recommended outside score.
  Verify the real UI at 1440x900, 390x844, 320 CSS px, normal and enlarged
  zoom with keyboard, no clipping. Actual Playwright checks if available;
  AppTest alone is not visual verification. Use relevant tests, avoid
  repeatedly running the full suite; full once if final cross-cutting
  release warrants. No paid calls, new API keys, real candidate data,
  unapproved installation, deployments or unrelated refactors.

Update PROGRESS.md with actual commands/results, observations, evidence,
sources, skips and limits; docs/README/demo for delivered behavior only.
Report real test pass/fail counts, actual end-to-end and browser status,
live/model limitations, launch/demo steps. Do not claim synthetic results
prove live semantic accuracy or hackathon victory. Do not stop until all
feasible gates implemented and tested; distinguish blocked gates, ask
owner for any required approval. Freeze scope at D1–D5. Do not push runtime
changes unless requested.
```
