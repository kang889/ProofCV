# ProofCV progress

The MVP runs locally. The synthetic browser and comparison runs completed. Live model validation, independent label review and real PDF layout validation remain release gates.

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

- [ ] R1 unified input workbench, reusable local evidence library, independent import/error recovery, safe public job/portfolio URL import and upload/paste fallback.
- [ ] R2 normal local-first requirement extraction with optional structured AI enrichment and explicit provider failure/preflight; preserve exact source excerpts and review.
- [ ] R3 batched but genuinely adaptive LangGraph/MCP investigation, persisted shared model-request budget, independent claim verification and synthetic live capability/evaluation gate.

Owner approved the input redesign and requested it explicitly close the agentic AI resume/portfolio gap. The design responds to the recorded live provider failures and 17-row local extraction above. See [implementation details and primary references](docs/INTAKE_AGENT_UPGRADE.md), [updated BUILD](BUILD.md), [UX](docs/UX.md) and [evaluation](docs/EVALUATION.md). The LLM remains required for live investigation, drafting and verification; no silent switch to demo. This is a documentation-only decision, not implementation or new test results. Use existing approved skills/tools, targeted tests after actual code changes, record actual outcomes and blockers. No runtime test or live provider call was performed for this documentation update.
