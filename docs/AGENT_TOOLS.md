# Developer agent toolkit — Codex and Kiro

Research and setup guidance only; no tools installed or authenticated during planning. ProofCV uses LangChain/LangGraph and MCP at runtime; the following tools help coding agents build and verify it. Do not confuse the two.

## Recommended, minimal toolset

| Tool / skill | Purpose | Direct reference |
|---|---|---|
| Root AGENTS.md | Shared project rules, evidence policy, test scope and definition of done | [OpenAI workflow example](https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex), [Kiro steering](https://kiro.dev/docs/steering/) |
| LangChain official skills | Current agent patterns, model/tools/state, structured outputs, MCP/HITL and evaluation | [langchain-ai/langchain-skills](https://github.com/langchain-ai/langchain-skills), [langchain plugins](https://github.com/langchain-ai/langchain-plugins) |
| Context7 docs plugin/MCP or CLI | Current API docs; particularly changing LangChain/MCP interfaces | [Context7 Codex plugin](https://github.com/upstash/context7/blob/master/plugins/codex/context7/README.md), [setup](https://github.com/upstash/context7/blob/master/docs/installation.mdx), [Kiro MCP](https://kiro.dev/docs/mcp/) |
| Playwright CLI skill | Inspect real UI, screenshots, accessibility snapshots, targeted journeys | [microsoft/playwright-cli](https://github.com/microsoft/playwright-cli), [skill install guide](https://github.com/microsoft/playwright.dev/blob/main/agent-cli/skills.mdx) |
| Project verification skill | Shared claim audit, privacy, scoped tests and export workflow | [Codex](../.agents/skills/proofcv-verification/SKILL.md), [Kiro](../.kiro/skills/proofcv-verification/SKILL.md) |
| Optional frontend-design skill | Intentional product-specific visual design; UX.md authoritative | [Anthropic frontend-design](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md) (review terms before install) |
| Optional code graph tooling | If Graphify already installed by owner, use selectively to find relationships and affected tests as repo grows; regular rg/pytest sufficient initially | Verify installed CLI/help/version; optional, not runtime dependency |

Do not install "ATS bypass" tools, generic agent swarms, broad permissions, or redundant plugin stacks. Verify official releases/setup and permissions. No keys in shared agent configs. Do not automatically send candidate data to coding agent MCP services, cloud traces, external logs or demos.

## Codex setup

- Root AGENTS.md is recognised; select current phase in BUILD.md/PROGRESS.md. [Codex workflow guide](https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex).
- Repo-local .agents/skills/proofcv-verification/SKILL.md; discover if supported or explicitly read. [OpenAI skills repository](https://github.com/openai/skills), [Agent Skills specification](https://agentskills.io/specification).
- Review [LangChain skills installation](https://github.com/langchain-ai/langchain-skills#installation). Official repo supports compatible Agent Skills clients via npx skills; select only relevant framework/agent and evaluation skills after confirming exact current names. Do not use Claude-specific plugin commands in Codex if unsupported; read docs directly if unavailable.
- Optional Context7 plugin, per vendor (OAuth may require user consent):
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

## Kiro setup

Kiro provides [Agent Skills](https://kiro.dev/docs/cli/skills/) under .kiro/skills, [AGENTS.md/steering](https://kiro.dev/docs/steering/), [MCP](https://kiro.dev/docs/mcp/) and optional [Powers](https://kiro.dev/docs/powers/). Don't assume specific power names exist; check [installation](https://kiro.dev/docs/powers/installation/) and compatible client version.

- Use shared root AGENTS.md and .kiro/skills/proofcv-verification/SKILL.md. Don't maintain conflicting spec; for custom CLI agents explicitly load necessary project resources following [configuration reference](https://kiro.dev/docs/cli/custom-agents/configuration-reference/), where appropriate. Keep user permission prompts enabled.
- Import selected official LangChain portable SKILL.md packages into Kiro workspace skills when compatible, following vendor README and Kiro docs; no Claude-specific plugin commands.
- Context7: follow [vendor installation](https://github.com/upstash/context7/blob/master/docs/installation.mdx) and [Kiro MCP configuration](https://kiro.dev/docs/mcp/); read-only docs endpoint or CLI skill suffices. Verify availability; otherwise consult official docs. No assumed identical CLI syntax.
- Playwright CLI shell use works for code-agents. For Kiro discovery, copy official installed Playwright SKILL.md folder and bundled references to .kiro/skills/playwright-cli according to Kiro import docs; check tool and skill versions. Avoid automating third-party authentication.
- Optional frontend-design guidance: read the official skill and terms; our UX.md remains the authority; no proprietary UI clone.

## Agent workflow

1. Read AGENTS.md, BUILD.md, PROGRESS.md. Choose only next incomplete phase. Read UX.md/EVALUATION.md only when relevant.
2. Locate code with rg. Consult exact current docs for changed API, installed package signature and version; lock dependencies. Record referenced source.
3. Implement small typed modules and actual local MCP transport. Use LangGraph conditional routing with read-only tool decisions, not fake tool calls or fixed prompt-only workflow.
4. Run impacted tests only, including relevant integration for shared schema/security/agent changes; targeted Playwright flow on UI change. Full core regression at release/cross-cutting need, no runtime suite for docs-only edits.
5. Check UI desktop/mobile synthetic screenshots, keyboard, evidence review and error states; use UX.md, not generic AI dashboard aesthetic.
6. Record real commands/outputs, limitations and remaining gate in PROGRESS.md. No claim of unrun test. Don't install unfamiliar tools, send private data or push unrelated changes without owner approval.

## Starter prompts

**P0 (Codex or Kiro):**
> Read AGENTS.md, BUILD.md, docs/AGENT_TOOLS.md and PROGRESS.md. Implement only P0 foundation using the linked official references. Confirm compatible package APIs/versions first. Create locked environment, typed schemas, safe local storage configuration, synthetic mock fixtures and focused tests. Do not implement P1 onward, upload private evidence, or run unnecessary full test suites. Update PROGRESS.md with actual commands/results and remaining limitations.

**Later phase:**
> Read the root agent instructions, BUILD.md, PROGRESS.md and relevant phase/UX/evaluation docs. Implement next incomplete phase only. Respect evidence, security and approval invariants. Use exact current docs and verify installed APIs. Run tests relevant to changed files and dependencies, inspect UI if changed, update PROGRESS honestly. Stop rather than invent functionality if permissions/API compatibility fail.
