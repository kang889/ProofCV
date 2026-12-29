# ProofCV

Upload your resume, paste a job posting, optionally list a few public GitHub repositories. ProofCV assesses the resume against the job, investigates authorised work for missing evidence, suggests cited improvements for human review, exports a checked document and regrades it against the same rubric.

**Current implementation at [1065189](https://github.com/kang889/ProofCV/commit/1065189b04c9e2ee271b28f86a6225a839d74b4e).** Results still separates Assessment, Improve resume and Build skills. The live model can appear ready while downstream actions lose the session check. An incomplete evidence check can also appear as a missing skill. Treat these results as unresolved until the [release gates](docs/EVALUATION.md#improvements-release-gates) pass.

**Approved next change.** Results will have **Assessment** and **Improvements**. Each requirement gets one clear next action. You can retry an incomplete check, answer a question, review a supported edit or explicitly request a practical AI plan. You enter repositories once on Inputs. See the [implementation order](BUILD.md#unified-improvements-implementation-order), [screen examples](docs/UX.md#improvements) and [Kiro handoff](docs/R11_KIRO_PROMPT.md).

**How scoring works.** Required qualifications are worth 2 points and preferred ones 1. Direct evidence earns full credit and partial evidence earns half. Behaviour, interests, working preferences and eligibility are separate. Only approved wording in a checked revised document can change the document score. Learning plans never earn points. The score describes resume coverage of this posting and cannot predict interviews.

## Run locally

Use Python 3.13 and uv. From the repository root in PowerShell:

```powershell
uv sync --locked --python 3.13
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
uv run --locked streamlit run src/proofcv/ui/app.py --server.address 127.0.0.1
```

Open [ProofCV on localhost](http://127.0.0.1:8501). With no API key, choose **Try sample (demo)**. Review the SQL suggestion, answer the clarification if shown, approve the reviewed document and compare the exported version with the original. The [demo guide](docs/DEMO.md) distinguishes simulated responses from real local processing.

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
