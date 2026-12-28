# ProofCV

Upload your resume, paste a job posting, optionally list a few public GitHub repositories, and click one button. ProofCV scores your resume against the posting, investigates your authorised work for missing evidence, suggests cited improvements you verify and approve, exports a checked document and regrades it against the same rubric.

**Available in the local app (R11).** Two screens, Inputs and Results. One action, **Analyse and improve my resume**, grades the resume, then runs an agentic workflow (real LangGraph + MCP) that investigates unmet requirements over your selected evidence, asks a focused question only when a personal contribution is ambiguous, and drafts independently verified suggestions. You accept, edit or reject each suggestion, approve the complete resume, and see an honest before/after computed from points (not rounded percentages). Required qualifications are worth 2 points, preferred ones 1; direct evidence earns full, partial half. Behaviours, interests, preferences and eligibility are shown separately and never scored. Adding evidence never adds points on its own — only the approved text in the regraded exported document can change the score.

**Limitations.** The score measures evidence in a document; it cannot predict interview odds. The offline journey (demo provider, real local MCP, mocked HTTP/GitHub) has end-to-end test coverage. **Live-model accuracy and rendered-browser accessibility are not yet verified** (no paid calls were made; Playwright was unavailable in the build environment). See [progress](PROGRESS.md) and the [demo guide](docs/DEMO.md).

## Run locally

Use Python 3.13 and uv. From the repository root in PowerShell:

```powershell
uv sync --locked --python 3.13
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
uv run --locked streamlit run src/proofcv/ui/app.py --server.address 127.0.0.1
```

Open [ProofCV on localhost](http://127.0.0.1:8501). In demo mode (no API key), click **Try sample (demo)** for a one-click synthetic scenario (a mocked, offline GitHub repo with attributable SQL work, and a missing Docker requirement), then **Find evidence and suggest improvements**, answer the SQL clarification, add the suggestion, approve and export to see the before/after. Demo model responses are simulated and labelled as such; the MCP transport, scoring and export are real. Demo output illustrates the workflow — it does not measure live-model quality.

Keep local data (default `.private/`), credentials and candidate files out of Git. Live processing sends job and resume content to the configured provider. Do not assume redaction is complete, especially for follow-up reads. Use synthetic or sanitised inputs.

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
