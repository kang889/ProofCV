# Developer agent toolkit — Codex and Kiro

> **R11 development entry point.** Use the tool guidance below. Earlier iteration prompts and their gates are historical. See the [R11 contract](R11_MVP.md) and [current Kiro/Codex prompt](R11_KIRO_PROMPT.md).

Research and setup guidance only; no tools installed or authenticated during planning. ProofCV uses LangChain/LangGraph and MCP at runtime; the following tools help coding agents build and verify it. Do not confuse the two.

## Current implementation handoff (D1–D5, 2026-12-28)

Use the corrected model-first D3/D4 contract, not the fixed catalog/GitHub loop or template in 16887a5. Use [AGENTS](../AGENTS.md), [BUILD D1–D5](../BUILD.md#r11-completion-amendment--product-dashboard-and-evidence-grounded-skill-development), [R11 Kiro prompt](R11_KIRO_PROMPT.md), [UX](UX.md#r11-screens) and [D1–D5 acceptance](EVALUATION.md#d1d5-release-gates) as the current contract. Previous starter prompts/phase gates below are historical as far as incompatible scope and manual evidence actions. Use existing six development tools when actually available/relevant. For D2 consult UI/UX Pro Max and Frontend Design before implementing original dashboard using Jobscan/Teal/roadmap.sh/Forage patterns; use Playwright CLI at normal zoom on actual pages; use Graphify only source code, not candidate records. For corrected D3 use the existing qualified Provider.structured / turn (review exact locked strict wire support using Context7/LangChain Skills), actual scoped MCP, redacted PlanningContext, model-directed safe query intents, persistent draft, optional final source enrichment/fallback. References and regression tests are in the updated source ledger; no unnecessary package/provider/install or paid search. Research source choice is runtime capability, not a developer skill substitute. Record actual usage, limitations and test outcomes, no check-box claims.

## Required development toolset (all six, where relevant)

| Tool / skill | Purpose | Direct reference |
|---|---|---|
| Root AGENTS.md | Shared project rules, evidence policy, test scope and definition of done | [OpenAI workflow example](https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex), [Kiro steering](https://kiro.dev/docs/steering/) |
| LangChain official skills | Current agent patterns, model/tools/state, structured outputs, MCP/HITL and evaluation | [langchain-ai/langchain-skills](https://github.com/langchain-ai/langchain-skills), [langchain plugins](https://github.com/langchain-ai/langchain-plugins) |
| Context7 docs plugin/MCP or CLI | Current API docs; particularly changing LangChain/MCP interfaces | [Context7 Codex plugin](https://github.com/upstash/context7/blob/master/plugins/codex/context7/README.md), [setup](https://github.com/upstash/context7/blob/master/docs/installation.mdx), [Kiro MCP](https://kiro.dev/docs/mcp/) |
| Playwright CLI skill | Inspect real UI, screenshots, accessibility snapshots, targeted journeys | [microsoft/playwright-cli](https://github.com/microsoft/playwright-cli), [skill install guide](https://github.com/microsoft/playwright.dev/blob/main/agent-cli/skills.mdx) |
| Project verification skill | Shared claim audit, privacy, scoped tests and export workflow | [Codex](../.agents/skills/proofcv-verification/SKILL.md), [Kiro](../.kiro/skills/proofcv-verification/SKILL.md) |
| Frontend Design skill | Intentional product-specific visual implementation; UX.md authoritative; use together with UI/UX Pro Max | [Anthropic frontend-design](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md) (review terms before install) |
| UI/UX Pro Max skill / workflow | Research interaction patterns, accessibility, visual hierarchy, typography and cohesive design tokens; critically adapt recommendations to UX.md | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/README.md) |
| Graphify | Source-code impact graph, relationships and affected tests; use selectively once real modules exist; never ingest candidate data | [Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify), verify installed CLI/help/version; not a runtime dependency |

Do not install "ATS bypass" tools, generic agent swarms, broad permissions, or redundant plugin stacks. Verify official releases/setup and permissions. No keys in shared agent configs. Do not automatically send candidate data to coding agent MCP services, cloud traces, external logs or demos.

## Required usage gates

| Capability | When to use | Evidence to record in PROGRESS.md |
|---|---|---|
| LangChain Skills | P0, P2–P3 and P5 for agent architecture, structured outputs, MCP and evaluation | Actual relevant skill/direct official guidance consulted and implementation decision |
| Context7 | P0 and when adding/changing version-sensitive dependency APIs; avoid redundant retrieval | Library docs/API version checked and pinned choice |
| UI/UX Pro Max | Before P4 UI coding, and meaningful interaction redesign | Brief design-system/interaction/accessibility decision note grounded in product tasks |
| Frontend Design | Together with UI/UX Pro Max before initial P4 design and when implementing/reviewing UI | How tokens, hierarchy, layout and actual screen choices meet UX.md |
| Playwright CLI | P4 interactive desktop/mobile and keyboard checks; targeted after UI changes | Actual snapshots/screenshots (synthetic only), flow(s), observed failures/fixes |
| Graphify | Once meaningful source exists, before cross-module changes and to determine affected test scope | Source-only graph/impact query and how selected tests were chosen; no constant rebuild |
| proofcv-verification | Every relevant phase | Provenance, privacy, correctness gates followed |

P0 preflight: check all six capabilities and local skill, record installed version/location, availability and intended use. Use actual installed functionality, not just mention skill names. If unavailable, tell the owner the concrete missing capability and direct official setup; ask for permission for install/auth, continue independent feasible phases, and mark the missing usage gate honestly. Do not silently substitute a general prompt for an agent skill or call a runtime simulation verified. Mandatory where relevant does not mean every tool in every phase.

Both UI skills must be consulted before finalizing the P4 design. Reconcile suggestions against UX.md, WCAG 2.2 and actual tasks; produce one coherent design token/layout and usability decision note, not two competing interfaces. Use Playwright after actual implementation. Graphify is for developer **source code only**: index src/tests and approved technical docs only, never profiles, resumes, exports, private repositories, raw traces, secrets or generated graph artifacts in public Git. Prefer local AST/dependency tooling; don't send code/data to remote services without explicit approval. Avoid full graph refresh after unrelated small changes, and use rg/pytest as supplementary evidence.

## R1–R3 upgrade preflight

For the [approved intake and agentic reliability upgrade](INTAKE_AGENT_UPGRADE.md), repeat relevant usage gates against the current source: source-only Graphify impact analysis; both UI/UX Pro Max and Frontend Design before input UI changes; LangChain Skills and Context7 for version-compatible tool/structured output/graph APIs and added URL parser dependencies; local proofcv-verification for provenance; targeted Playwright CLI after R1/R2 and final focused review. Consult direct primary sources linked in the upgrade. Record actual tool usage/decisions and missing capabilities in PROGRESS; no unnecessary installations, full-suite runs, raw candidate/cloud trace data, or claims of tool use without execution.

## Codex setup

- Root AGENTS.md is recognised; select current phase in BUILD.md/PROGRESS.md. [Codex workflow guide](https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex).
- Repo-local .agents/skills/proofcv-verification/SKILL.md; discover if supported or explicitly read. [OpenAI skills repository](https://github.com/openai/skills), [Agent Skills specification](https://agentskills.io/specification).
- Review [LangChain skills installation](https://github.com/langchain-ai/langchain-skills#installation). Official repo supports compatible Agent Skills clients via npx skills; select only relevant framework/agent and evaluation skills after confirming exact current names. Do not use Claude-specific plugin commands in Codex if unsupported; read docs directly if unavailable.
- Context7 plugin, per vendor (OAuth may require user consent):
  ```bash
  codex plugin marketplace add upstash/context7
  codex plugin add context7@context7-marketplace
  ```
  Or documented setup `npx ctx7 setup --codex`. Choose one, not both; review local agent config changes, never commit credentials.
- Playwright CLI (from official registry) if not installed:
  ```bash
  npm install -g @playwright/cli
  playwright-cli install --skills=agents
  playwright-cli --help
  ```
  Verify current official commands, use local synthetic test URLs and targeted browser checks. Do not automate real login/private applications.
- UI/UX Pro Max: [official README](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/README.md) documents Codex CLI skill support; human owner follows current install instructions and authorises any setup. Load installed skill before P4 plus [Frontend Design](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md) from an appropriately installed compatible Agent Skills package. Review licence/terms; do not vendor third-party skills without permission. Use exact approved UX and test decisions, not generic templates.
- Graphify: [official repo](https://github.com/Graphify-Labs/graphify) documents graphifyy package and Codex integration. Check existing graphify CLI and installed skill first; if needed, owner may follow official install instructions (e.g. uv tool install graphifyy then graphify codex install --project, verify version/commands). Use source-only paths with local graph, never scan entire home or private candidate data. Do not commit generated graph output.

## Kiro setup

Kiro provides [Agent Skills](https://kiro.dev/docs/cli/skills/) under .kiro/skills, [AGENTS.md/steering](https://kiro.dev/docs/steering/), [MCP](https://kiro.dev/docs/mcp/) and optional [Powers](https://kiro.dev/docs/powers/). Don't assume specific power names exist; check [installation](https://kiro.dev/docs/powers/installation/) and compatible client version.

- Use shared root AGENTS.md and .kiro/skills/proofcv-verification/SKILL.md. Don't maintain conflicting spec; for custom CLI agents explicitly load necessary project resources following [configuration reference](https://kiro.dev/docs/cli/custom-agents/configuration-reference/), where appropriate. Keep user permission prompts enabled.
- Import selected official LangChain portable SKILL.md packages into Kiro workspace skills when compatible, following vendor README and Kiro docs; no Claude-specific plugin commands.
- Context7: follow [vendor installation](https://github.com/upstash/context7/blob/master/docs/installation.mdx) and [Kiro MCP configuration](https://kiro.dev/docs/mcp/); read-only docs endpoint or CLI skill suffices. Verify availability; otherwise consult official docs. No assumed identical CLI syntax.
- Playwright CLI shell use works for code-agents. For Kiro discovery, copy official installed Playwright SKILL.md folder and bundled references to .kiro/skills/playwright-cli according to Kiro import docs; check tool and skill versions. Avoid automating third-party authentication.
- UI/UX Pro Max: official README documents Kiro workflow mode (slash command); consult current install directions for the owner's actual Kiro version; human owner installs if needed, then invoke its workflow before P4. Use compatible Frontend Design skill guidance together; UX.md remains authority, no proprietary UI clone.
- Graphify: check official project/current CLI version; if no documented Kiro skill integration, use trusted installed local CLI for source-only navigation/impact through Kiro shell. Do not claim a Kiro-specific plugin exists without evidence.

## Agent workflow

1. Read AGENTS.md, BUILD.md, PROGRESS.md. Preflight all required tools; when asked to build entire MVP, proceed P0–P5 in order; otherwise choose requested/next incomplete phase. Read UX.md/EVALUATION.md when relevant.
2. Locate code with rg. Consult exact current docs for changed API, installed package signature and version; lock dependencies. Record referenced source.
3. Implement small typed modules and actual local MCP transport. Use LangGraph conditional routing with read-only tool decisions, not fake tool calls or fixed prompt-only workflow.
4. Run impacted tests only, including relevant integration for shared schema/security/agent changes; targeted Playwright flow on UI change. Full core regression at release/cross-cutting need, no runtime suite for docs-only edits.
5. Consult both UI/UX Pro Max and Frontend Design before P4 coding; document decisions. Use Playwright CLI to check desktop/mobile synthetic screenshots, keyboard, evidence review and error states; use UX.md, not generic AI dashboard aesthetic. Use Graphify source-only impact queries where relevant to select scoped tests.
6. Record real commands/outputs, limitations and remaining gate in PROGRESS.md. No claim of unrun test. Don't install unfamiliar tools, send private data or push unrelated changes without owner approval.

## Starter prompts

**Entire MVP (Codex or Kiro):**
> Read AGENTS.md, BUILD.md, docs/UX.md, docs/EVALUATION.md, docs/AGENT_TOOLS.md and PROGRESS.md. Build the full approved MVP P0–P5 in order. Use all six required capabilities where relevant (LangChain Skills, Context7, UI/UX Pro Max, Frontend Design, Playwright CLI, Graphify), plus proofcv-verification. Preflight them; record actual use/decisions; report unavailable tools and continue feasible independent work without unauthorised installs. Consult both UI skills before UI design, visually verify actual screens with Playwright, use Graphify source-only impact analysis to scope tests. Build true bounded MCP evidence investigation, deterministic scores, independent claim verification and human approval; export verified documents only. Use synthetic/mock fixtures if creds unavailable, distinguish live from mock validation. Run only relevant tests and necessary final core regression. Compare against both evaluation baselines; don't invent results. Update PROGRESS.md after every phase. Do not stop at P0 unless genuinely blocked; preserve privacy and keep public repo free of private inputs. Report final feasible implementation, actual measurements, limitations and run instructions.



**P0 (Codex or Kiro):**
> Read AGENTS.md, BUILD.md, docs/AGENT_TOOLS.md and PROGRESS.md. Implement only P0 foundation using the linked official references. Confirm compatible package APIs/versions first. Create locked environment, typed schemas, safe local storage configuration, synthetic mock fixtures and focused tests. Do not implement P1 onward, upload private evidence, or run unnecessary full test suites. Update PROGRESS.md with actual commands/results and remaining limitations.

**Later phase:**
> Read the root agent instructions, BUILD.md, PROGRESS.md and relevant phase/UX/evaluation docs. Implement next incomplete phase only. Respect evidence, security and approval invariants. Use exact current docs and verify installed APIs. Run tests relevant to changed files and dependencies, inspect UI if changed, update PROGRESS honestly. Stop rather than invent functionality if permissions/API compatibility fail.


## R6 tool usage and portable skill authoring

This is an implementation gate, not a report of completed work. Follow the exact reference ledger [UX U1–U7](UX.md#r60--baseline-and-design-reference-ledger), [distribution D1–D9](DISTRIBUTION.md#2-evidence--source-ledger). Use all six existing developer capabilities where relevant; do not turn them into runtime dependencies.

- **UI/UX Pro Max + Frontend Design:** both before changing UI; critique actual 100%-zoom ProofCV and the four cited applications, preserve the approved original product look, validate contrast and responsive layout. Refer to the concrete native component APIs in UX.md rather than generating a dashboard from scratch.
- **Context7:** check actual pinned Streamlit 1.55.0 signatures (`container`, `columns`, `dataframe`, `status`, sidebar, form/upload/download). Newer docs are not proof of installed support. Use the official versioned docs if unavailable.
- **LangChain Skills:** consult existing graph/actual MCP contracts only if relevant to maintaining integration/progress boundaries, not to rebuild agent or change model. R5 remains separate.
- **Graphify:** source-only impact from UI to existing service/scoring/validation/export and tests; do not index resumes, profile DB, secrets, output or logs.
- **Playwright CLI:** use existing synthetic browser fixtures and 1440×900/390px/320px reflow + actual 200% zoom, inspect screenshots; target selection, consent, partial state, approval/export. No paid provider checks for visual tests.
- **End-user skill creation:** use [Agent Skills spec](https://agentskills.io/specification) and [Anthropic skill-creator upstream](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md) as format/evaluation reference, not as extra mandatory install or permission to copy source. Derive `skills/proofcv/SKILL.md` from ProofCV source, use official skills-ref format validator and documented Codex/Kiro/Claude installation. Distinct developer skill vs product deliverable; ZIP and standalone MD from one canonical file. Test available hosts with synthetic inputs only; report unsupported or unavailable hosts. No new API provider, MCP integration to arbitrary host or false runtime parity. See [DISTRIBUTION.md](DISTRIBUTION.md).

**R6 scoped implementation prompt:**
> Read AGENTS.md, BUILD.md R6, docs/UX.md R6, docs/DISTRIBUTION.md, docs/EVALUATION.md `8, docs/AGENT_TOOLS.md and PROGRESS.md. Use the existing repo-local proofcv-verification skill and all six relevant developer tools, with concrete source references U1–U7/D1–D9. Implement R6.0–R6.7 sequentially through feasible UI/distribution/test stages. Preserve current real agent, provider, evidence, scoring, recovery, verifier and approval/export. Use installed Streamlit 1.55 native APIs and existing source, no framework rewrite or copied interface. Author the user skill using the official standard and current ProofCV contracts; generate skill ZIP and identical Markdown only from tagged canonical content, with no secrets or candidate data. Do not publish/tag or choose licensing without owner approval; test a temporary reviewed local build instead. R5 already passed small live cases, scale still pending; don't make paid requests for R6. Run only impacted tests, targeted Playwright, visual inspect all three stages, document actual results/limitations and remaining release gates in PROGRESS.md.


## R7 development gate — reliability before features

Read [R7 source ledger and implementation contract](INVESTIGATION_RELIABILITY.md). Use repository proofcv-verification skill; LangChain Skills and Context7 for exact pinned LangGraph/ChatOpenAI route and serialized wire tests; Graphify source-only impacted graph/provider/storage/score/recovery tests; UI/UX Pro Max + Frontend Design only for targeted correctness/legibility of status and gating (no redesign); Playwright CLI if present for targeted partial and resume states, otherwise AppTest and disclose pixel-level limitation. Do not install tools without approval, invoke tools merely to tick boxes, or use real candidate evidence in developer tooling. Preserve models/framework/lock. Complete R7.1–R7.5 offline, ask once for a fresh paid synthetic allowance before running a live gate; optional final decision on actual release remains owner-controlled. Do not restart R6 or rebundle until scale acceptance.


## R8 final implementation gate

The current owner-approved scope is [R8 T1–T7](R8_FINAL_RELIABILITY.md). Use the [final Kiro prompt](R8_KIRO_PROMPT.md) exactly as the task, adapting only actual pinned APIs and verified tool availability. Reuse LangChain Skills/Context7 for then-installed API; Graphify source-only impact for targeted tests; UI/UX Pro Max and Frontend Design only for required status and structured review correctness; Playwright CLI if present otherwise AppTest, document visual limitation. Complete feasible offline gates before paid synthetic live testing. Owner has approved a hard cumulative maximum US$0.25 for R8 testing, including qualification, every HTTP call, retries/debugging and processes, guarded by persistent reservation; do not reset or overspend. No unnecessary test runs, new tooling installs, architecture rewrite, release or unrelated changes. No new paid calls for documentation.


## R9 amended implementation (baseline prompt; R10 supersedes)
Use [R9 contract and G1–G10 source ledger](R9_RESUME_GRADER.md) and [amended Kiro prompt](R9_KIRO_PROMPT.md). Initial no-MCP R9 prompt and old R8/distribution prompts are superseded for this work. Existing pinned LangGraph, LangChain, MCP Python v1.26 stdio FastMCP/ClientSession, parser/schema/storage/score, native Streamlit 1.55; real grade-specific StateGraph and restricted bulk local MCP, at most one model-directed exact read, never old investigative agent. G8 official runtime source docs and G9/G10 UI/UX/accessibility references are mandatory alongside G1–G7. Use relevant installed LangChain Skills/Context7, Graphify source-only impact, UI/UX Pro Max and Frontend Design, Playwright CLI or AppTest if unavailable; do not install libraries/tools or use them gratuitously. Verify all exposed screen/state layouts with screenshots and focused interactions, record actual visual gaps. Target only affected offline graph/MCP/source/strict HTTP/scoring/new UI tests; no redundant full suite, old R8 scale or legacy export tests unless explicitly justified shared contract. No paid API tests authorized, no reset/use prior remainder. Finish feasible implementation and log actual outcomes/limitations, proposed future grade-only live check.


## R10 prompt (historical)
Use [R10 contract A1–A8](R10_ASSESSMENT_POLICY.md) and [R10 Kiro/Codex prompt](R10_KIRO_PROMPT.md), replacing the R9-only implementation prompt for that iteration. Reuse installed pinned Pydantic/Provider.structured/EnrichmentWire, existing grade graph and real local MCP, deterministic scorer and native Streamlit. No new agent or MCP tools; classification job-only, typed evidence-specific evaluation and score policy, shared rubric detail. Relevant available LangChain Skills/Context7, source-only Graphify, UI/UX Pro Max and Frontend Design and targeted AppTest/Playwright; no install without permission. Use only impacted gold/strict-wire/transport/scoring/view validation (`7); no full-suite repetition, old paid test or new spend. Log references/actual commands/outcomes/limits in PROGRESS.
