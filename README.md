# ProofCV

ProofCV is transitioning to a simple local resume grader: upload a resume, paste a job description and analyse it against a transparent job-specific rubric. [R9](docs/R9_RESUME_GRADER.md) is the approved direction, implementation pending; older executable scope described below remains historical/current legacy behavior until updated.

**Current limitation:** R8 live scale remained incomplete despite offline fixes. R9 is the approved simplified workflow and rubric-first redesign; it is not implemented or live-validated yet. Read [R9 contract](docs/R9_RESUME_GRADER.md) and [progress](PROGRESS.md). Do not repeatedly restart paid legacy investigations. Existing run instructions below describe the current legacy application until R9 is implemented.

## Run locally (actual agent)

Use Python 3.13 and uv. From the repository root in PowerShell:

```powershell
uv sync --locked --python 3.13
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
uv run --locked python -m proofcv
uv run --locked streamlit run src/proofcv/ui/app.py --server.address 127.0.0.1
```

Open [ProofCV on localhost](http://127.0.0.1:8501). Select **Load synthetic example** to try the three-step workflow without credentials. Demo mode uses local heuristics and verifies verbatim candidate statements only. Try changing a proposed result to an unsupported number to see how re-verification gates approval.

A public GitHub repository can be selected anonymously. For a private repository, set `PROOFCV_GITHUB_TOKEN` to a fine-grained token with read-only Contents access to that repository.

Install [LibreOffice](https://www.libreoffice.org/download/download-libreoffice/) for PDF conversion. If the executable is outside the default paths, set `PROOFCV_SOFFICE` to its full path. DOCX and private evidence reports are available when PDF conversion is unavailable.

## Download and usage options

ProofCV ships as one product with three entry points. Only the first runs the actual application; the other two are guided modes that use your own host or chat model and make no claim of ProofCV's verified runtime, independent verifier or verified export.

### Run the local agent

This is the actual LangGraph/MCP application. Download the source from GitHub using **Code → Download ZIP**, or clone the repository, then extract it and open a terminal in the source root. Use Python 3.13 and uv, following the locked flow from [Run locally](#run-locally-actual-agent) above:

```powershell
uv sync --locked --python 3.13
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
uv run --locked python -m proofcv
uv run --locked streamlit run src/proofcv/ui/app.py --server.address 127.0.0.1
```

Open [ProofCV on localhost](http://127.0.0.1:8501) and select **Load synthetic example** for the no-key demo. The demo uses local heuristics and sends no paid request. Genuine live mode uses your own configured OpenAI provider credentials and explicit paid consent, per [Official OpenAI live mode](#official-openai-live-mode); you pay your provider. Never put a key or candidate files in chat, source files, screenshots or GitHub.

### Use the guided skill

The portable `skills/proofcv/` directory (canonical file [`skills/proofcv/SKILL.md`](skills/proofcv/SKILL.md)) gives a supported Agent Skills host the same evidence-first method using **your host's model and authorised files/tools**. It needs no separate ProofCV key, but your host subscription, model credits, limits and tool permissions still apply.

- **Codex:** copy the `proofcv/` folder into `.agents/skills/proofcv/` (workspace) or `~/.agents/skills/proofcv/`, then invoke it by name.
- **Kiro:** copy the folder into `.kiro/skills/proofcv/` (Kiro CLI 3.7.1+ also reads `.agents/skills/`), then ask Kiro to use ProofCV.
- **Claude:** on a supported plan, upload the skill ZIP via **Customize → Skills**.

Guided mode is an instruction-only guided assessment. It is not the tested local graph, the real ProofCV MCP, the independent verifier, the deterministic runtime score, or the verified DOCX/PDF export.

### Use with a chat model

Attach or paste the identical `ProofCV-guided.md` (byte-for-byte the canonical [`SKILL.md`](skills/proofcv/SKILL.md)) into any compatible chat model with your resume, the job posting and selected evidence, then say: *"Use the ProofCV guided workflow to assess this job against my evidence; ask before drafting."* This uses your existing model access and needs no ProofCV key. There is no promise of source access, a local executable, a persistent store, a guaranteed structured result, a verified DOCX/PDF, or identical results across models.

**Release assets are not published yet.** Tested, tagged `proofcv-agent.zip`, `proofcv-skill.zip` and `ProofCV-guided.md` will be attached to a GitHub release only after owner-approved verification and license selection. Until then, use **Code → Download ZIP** for the agent and the in-repo [`skills/proofcv/`](skills/proofcv/) folder for the guided modes. See the [download and skill implementation plan](docs/DISTRIBUTION.md), including the license/publication gate.

The [R6 UI redesign](docs/UX.md#r6--evidence-investigation-workspace-approved-pending) is implemented: a sidebar model panel, a two-column Inputs screen, a selectable requirements grid with an adjacent evidence inspector and real agent-activity, and a resume preview beside claim review. R5 minimal and two-criterion small live cases passed; the 17-criterion scale gate remains pending. See [measured results](PROGRESS.md).

## Workflow

1. **Inputs.** Upload or paste a master resume. Paste job text or a public HTTPS link, or upload the posting as PDF, DOCX or TXT. Add optional portfolio, GitHub and document evidence as needed. Review imported web text before analysing. Use paste or upload for pages that block access or need JavaScript. Saved evidence is ready for the next job.
2. **Requirements & evidence.** Review and save the locally extracted requirements. Use the saved posting to classify or ignore ambiguous segments, or request AI interpretation when the model is ready. Live investigation uses LangGraph and local MCP to choose whether to search, read or inspect sources before assessing groups of related requirements. Open a criterion to inspect the supporting excerpt and ownership.
3. **Review & export.** Confirm your resume identity and candidate statements. Recheck changes and resolve unsupported lines before approving the verified draft. Resume coverage uses the same requirement weights as candidate fit.

Local records are stored under `.private/` by default, including previous runs and retained snapshots. Keep resume inputs, private evidence, credentials and downloaded artifacts outside public Git. ProofCV only prepares files for the candidate.

## Official OpenAI live mode

Local import, extraction and review work without a key. To enable the official Responses API, update these values in your ignored `.env`. Enter a key from your [OpenAI API project](https://platform.openai.com/api-keys).

```dotenv
PROOFCV_PROVIDER=openai
PROOFCV_MODEL=gpt-6.1-terra
PROOFCV_OPENAI_BASE_URL=https://api.openai.com/v1
PROOFCV_REASONING_EFFORT=low
PROOFCV_ALLOW_PAID=true
OPENAI_API_KEY=<your OpenAI API key>
```

Restart Streamlit after editing `.env`. Values already set in the process environment take precedence. In **Live model**, approve the paid synthetic check and select **Test live model**. The same provider configuration must show **Ready** before sending application evidence. ProofCV sends selected, redacted excerpts with Responses storage disabled. If a request fails, the saved posting, reviewed criteria and completed evidence remain available.

The paid CLI requires both the `.env` opt-in and explicit approval for the command. Example with a US$0.25 allowance:

```powershell
uv run --locked python -m proofcv.live_check --stage minimal --allow-paid --max-usd 0.25
```

With an approved allowance, `--stage full --repeat 2` adds two complete two-criterion runs, and `--stage scale --repeat 2` also adds one 17-criterion run. Each stage starts only after the preceding one passes. The command records returned usage, an estimate at standard Terra rates, and reservations for requests with missing usage. See [R5 results](PROGRESS.md#r5-official-openai-migration).

The default request limit is 20 seconds. `PROOFCV_REQUEST_SECONDS` accepts 20–60. Explicit legacy OpenRouter configuration still uses exact free IDs, a zero-price route and separate qualification.

## Validate

```powershell
uv run --locked pytest -q
uv run --locked python -m eval.compare_batches --output eval/results/r1-r3-batches.json
uv run --locked python -m eval.run --dataset eval/datasets/heldout --baseline all --output eval/results/run.json
```

Use the staged `proofcv.live_check` CLI for official live acceptance. The default comparison measures a keyword baseline, a single-prompt contract stub, and ProofCV with a stub model over real local MCP. See [evaluation results](eval/results/run.json) and the [evaluation protocol](docs/EVALUATION.md).

For the synthetic browser test, start the app with a fresh `PROOFCV_DATA_DIR`, then run:

```powershell
playwright-cli -s=proofcv open http://127.0.0.1:8501 --browser=msedge
playwright-cli -s=proofcv run-code --filename=tests/e2e/workbench.js
playwright-cli -s=proofcv close
```

Use `tests/e2e/intake.js` with a separate fresh synthetic store to check uploads, failed optional imports and evidence reuse.

See the [implementation contract](BUILD.md), [UX contract](docs/UX.md), [distribution plan](docs/DISTRIBUTION.md), [R7 reliability plan](docs/INVESTIGATION_RELIABILITY.md), [developer setup](docs/AGENT_TOOLS.md), and [progress log](PROGRESS.md).


### Current R8 work

[R8 final corrective contract](docs/R8_FINAL_RELIABILITY.md) is approved for implementation, not yet proven complete. It targets realistic 24+ criterion investigation and durable recovery, structured complete master-resume tailoring, numeric literal vs measured-result checks, portfolio ownership, verified draft and checked export. Existing live examples above remain historical/current CLI usage; use the proposed R8-specific stage only after implemented and tested. Development paid validation is capped at US$0.25 cumulatively for R8, not per run, before any actual paid HTTP call; only synthetic fixtures. See [progress](PROGRESS.md#r8--owner-approved-final-corrective-contract-2026-12-25) and [developer prompt](docs/R8_KIRO_PROMPT.md).


### R9 implemented baseline (historical direction)

[Approved R9](docs/R9_RESUME_GRADER.md) replaces the primary repeated agent investigation/drafting flow with resume upload + posting paste + one Analyse action, a bounded **LangGraph / LangChain / genuine local MCP** resume-only grading workflow and clear Results rubric. MCP retrieves the complete selected resume in a bounded local packet; the grade model may request at most one additional scoped context read if justified. No external evidence or drafting in primary analysis. It is a resume evidence match, not an employer ATS score. All exposed screens/states must be readable, including mobile, loading and errors. The earlier usage/agent distribution descriptions above document the historical legacy implementation; the amended spec supersedes the earlier no-MCP R9 proposal. [Amended Kiro prompt](docs/R9_KIRO_PROMPT.md). R9 runtime implementation and offline tests were subsequently logged in PROGRESS.md; independent live accuracy/visual validation remain pending.


### Current R10 direction

[Approved R10](docs/R10_ASSESSMENT_POLICY.md) improves requirement classification and evidence-appropriate grading on the existing real LangGraph/MCP flow. The numerical Resume match is limited to demonstrable skills/experience; behavioral competencies, preferences and eligibility are assessed separately without unsupported personality or motivational inference. Required/Preferred remains orthogonal. This is the approved plan, not yet implemented at this commit. Same one-click input/results; older scores retain their policy. [Implementation prompt](docs/R10_KIRO_PROMPT.md). No extra paid test authorization.
