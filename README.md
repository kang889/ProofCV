# ProofCV

Upload your resume, paste a job posting, optionally list a few public GitHub repositories. ProofCV assesses the resume against the job, investigates authorised work for missing evidence, suggests cited improvements for human review, exports a checked document and regrades it against the same rubric.

**Current checkout (R11, [16887a5](https://github.com/kang889/ProofCV/commit/16887a52cffbe7f5e2b40ff45e406ade5ed954ed)):** Two screens, one analysis submit, automatic investigation with selected public repos and Results tabs Assessment / Improve resume / Build skills. Required qualifications are worth 2 points, preferred 1; direct evidence earns full, partial half. Behavioral, motivation, working preferences and eligibility are outside score. Only approved text actually in the checked revised document can change the document score; not an ATS score or interview prediction. Initial Build skills currently searches a reviewed small catalogue + GitHub and builds fixed templates; no usable result may return an empty plan. It does not yet use the live model to design personalised learning tasks. Offline tests were reported (simulated provider, real local MCP and scoring/export, mocked HTTP); live-model and rendered-browser validation remain open.

**Approved next implementation (corrected D3/D4, not yet shipped):** the configured AI will recommend concrete personalised next steps before searching, then optionally enrich with observed resources via scoped MCP. Extend an applicable project, build a standalone practice task or complete relevant training/simulation, with specific steps, artifacts and completion checks. No repository or external source hit required for a useful model-generated plan; unverified references labelled, no fake links or automatic points. See [BUILD](BUILD.md#d3--model-first-improvement-planner-with-bounded-research-corrected-contract), [UX](docs/UX.md#r11-screens), [progress](PROGRESS.md), [demo](docs/DEMO.md) and [Kiro handoff](docs/R11_KIRO_PROMPT.md). Do not confuse intended behavior with shipped functionality; hosted broad-web search optional and not capability-verified.

## Run locally

Use Python 3.13 and uv. From the repository root in PowerShell:

```powershell
uv sync --locked --python 3.13
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
uv run --locked streamlit run src/proofcv/ui/app.py --server.address 127.0.0.1
```

Open [ProofCV on localhost](http://127.0.0.1:8501). In demo mode (no API key), click **Try sample (demo)** for a one-click synthetic scenario (a mocked, offline GitHub repo with attributable SQL work, and a missing Docker requirement), the current sample automatically investigates; open **Improve resume**, answer the SQL clarification if shown, add the suggestion, approve and export to see the before/after. Demo model responses are simulated and labelled as such; the MCP transport, scoring and export are real. Demo output illustrates the workflow — it does not measure live-model quality.

Keep local data (default `.private/`), credentials and candidate files out of Git. Live processing sends relevant job and resume content and authorised supporting repository excerpts to the configured provider. Do not assume redaction is complete, especially for follow-up reads. Use synthetic or sanitised inputs.

## Official OpenAI live mode

Optional and billable. Use the repository's [configuration example](.env.example) and your own ignored `.env`. Use the model supported by this checkout. Set the provider to `openai`, set your own `OPENAI_API_KEY` locally and enable `PROOFCV_ALLOW_PAID` only if you accept the cost. Restart Streamlit. In **Live model**, review the estimated charge and approve **Test live model**. Application analysis uses additional provider credits. A ready connection does not certify assessment accuracy.

## Download and usage options

Use **Code → Download ZIP** or clone this repository to run the local app. For instruction-only use, the following options depend on your own host, files and permissions.

### Use the guided skill

The portable `skills/proofcv/` directory (canonical file [`skills/proofcv/SKILL.md`](skills/proofcv/SKILL.md)) gives a supported Agent Skills host the same evidence-first method using **your host's model and authorised files/tools**. It needs no separate ProofCV key, but your host subscription, model credits, limits and tool permissions still apply.

- **Codex:** copy the `proofcv/` folder into `.agents/skills/proofcv/` (workspace) or `~/.agents/skills/proofcv/`, then invoke it by name.
- **Kiro:** copy the folder into `.kiro/skills/proofcv/` (Kiro CLI 3.7.1+ also reads `.agents/skills/`), then ask Kiro to use ProofCV.
- **Claude:** on a supported plan, upload the skill ZIP via **Customize → Skills**.

Guided mode is an instruction-only guided assessment. It is not the tested local graph, the real ProofCV MCP, the independent verifier, the deterministic runtime score, or the verified DOCX/PDF export.

### Use with a chat model

Attach or paste the identical `ProofCV-guided.md` (byte-for-byte the canonical [`SKILL.md`](skills/proofcv/SKILL.md)) into any compatible chat model with your resume, the job posting and selected evidence, then say: *"Use the ProofCV guided workflow to assess this job against my evidence; ask before drafting."* This uses your existing model access and needs no ProofCV key. There is no promise of source access, a local executable, a persistent store, a guaranteed structured result, a verified DOCX/PDF, or identical results across models.

**Release assets are not published yet.** Tested, tagged `proofcv-agent.zip`, `proofcv-skill.zip` and `ProofCV-guided.md` will be attached to a GitHub release only after owner-approved verification and license selection. Until then, use **Code → Download ZIP** for the agent and the in-repo [`skills/proofcv/`](skills/proofcv/) folder for the guided modes. See the [download and skill implementation plan](docs/DISTRIBUTION.md), including the license/publication gate.

## For contributors and coding agents

Start with [AGENTS](AGENTS.md) and the [build order](BUILD.md). Read the [MVP contract](docs/R11_MVP.md), [implementation references](docs/R11_SOURCES.md), [screen design](docs/UX.md#r11-screens) and [acceptance cases](docs/EVALUATION.md#r11-acceptance). Use the [Kiro/Codex handoff](docs/R11_KIRO_PROMPT.md) for the next implementation pass. Check [PROGRESS](PROGRESS.md) before claiming a feature is available.
