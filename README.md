# ProofCV

ProofCV is a local workbench for tailoring a technical resume. Review a job's requirements, investigate selected evidence, confirm the proposed claims, and download a resume with a separate private evidence report.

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

The source is currently downloadable from GitHub using **Code → Download ZIP** (or clone the repository). Extract it, open a terminal in the source root, and follow the locked local run instructions above. This is the actual LangGraph/MCP application. Its synthetic demo needs no API key; genuine live mode requires a user's own configured provider credentials and explicit paid consent. Do not share a key or candidate files in GitHub.

**Planned R6 downloads (not released yet):** a tested tagged agent ZIP, a portable `proofcv-skill.zip` for supported Agent Skills clients (Codex, Kiro, Claude where available), and the identical `ProofCV-guided.md` for attachment/paste in a chat model. Guided mode uses the host's model and available tools; it needs no separate ProofCV key but host usage limits/costs apply. Guided output is not ProofCV's independently verified runtime/export. See the [download and skill implementation plan](docs/DISTRIBUTION.md), including license/publication gate; direct release asset links will be added only when tested and published.

The [R6 UI redesign](docs/UX.md#r6--evidence-investigation-workspace-approved-pending) is approved but not implemented as of this documentation update. R5 minimal and two-criterion small live cases passed; the 17-criterion scale gate remains pending. See [measured results](PROGRESS.md#r5-paid-synthetic-validation).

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

See the [implementation contract](BUILD.md), [UX contract](docs/UX.md), [distribution plan](docs/DISTRIBUTION.md), [developer setup](docs/AGENT_TOOLS.md), and [progress log](PROGRESS.md).
