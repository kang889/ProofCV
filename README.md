# ProofCV

Upload your resume, paste a job posting and see what your resume demonstrates for each requirement. Select a row to read the evidence behind the assessment.

**Available in the local app (R10).** Inputs and Results, a job-specific rubric and a resume-only score. Required qualifications are worth 2 points, preferred ones 1. Direct evidence earns full points, partial evidence earns half. Behaviors, interests, work preferences and eligibility are shown separately. A resume cannot establish that you like startup work just because you worked at a startup.

**Limitations.** The score measures evidence in a document. It cannot predict interview odds. The latest grading changes have offline test coverage. Live accuracy and browser accessibility still need verification. An incomplete classification can leave rows unresolved and the current retry may miss those segments. Treat such results as incomplete. See [progress](PROGRESS.md).

**Planned next (R11).** Optionally search selected work for missing evidence, review cited changes, approve a complete document and compare its checked DOCX with the original using the same rubric. These features are a [build plan](docs/R11_MVP.md). Legacy export modules are separate from the current grading interface.

## Run locally (actual agent)

Use Python 3.13 and uv. From the repository root in PowerShell:

```powershell
uv sync --locked --python 3.13
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
uv run --locked python -m proofcv
uv run --locked streamlit run src/proofcv/ui/app.py --server.address 127.0.0.1
```

Open [ProofCV on localhost](http://127.0.0.1:8501). The demo provider uses local stubs. Try a synthetic resume file with “Built C++ tools and Python scripts” and a posting with separate requirements for C++, Python and SQL. Choose **Analyse resume**, then inspect the rubric and a row's evidence. Demo output illustrates the interface. It does not measure live model quality.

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
