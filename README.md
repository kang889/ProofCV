# ProofCV

ProofCV is a local workbench for tailoring a technical resume. Review a job's requirements, investigate selected evidence, confirm the proposed claims, and download a resume with a separate private evidence report.

## Run locally

Use Python 3.13 and uv. From the repository root in PowerShell:

```powershell
uv sync --locked --python 3.13
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
uv run --locked python -m proofcv
uv run --locked streamlit run src/proofcv/ui/app.py
```

Open [ProofCV on localhost](http://127.0.0.1:8501). Select **Load synthetic example** to try the three-step workflow without credentials. Demo mode uses local heuristics and verifies verbatim candidate statements only. Try changing a proposed result to an unsupported number to see how re-verification gates approval.

Configure `PROOFCV_PROVIDER=openai`, `PROOFCV_MODEL` and `OPENAI_API_KEY` in your ignored `.env` to use a LangChain chat model that supports tool calling and structured outputs. ProofCV sends selected, redacted job and evidence snippets to the configured provider. `PROOFCV_OPENAI_BASE_URL` supports a compatible endpoint. A public GitHub repository can be selected anonymously. For a private repository, set `PROOFCV_GITHUB_TOKEN` to a fine-grained token with read-only Contents access to that repository.

Install [LibreOffice](https://www.libreoffice.org/download/download-libreoffice/) for PDF conversion. If the executable is outside the default paths, set `PROOFCV_SOFFICE` to its full path. DOCX and private evidence reports are available when PDF conversion is unavailable.

## Workflow

1. **Inputs.** Upload or paste a master resume. Paste job text or a public HTTPS link, or upload the posting as PDF, DOCX or TXT. Add optional portfolio, GitHub and document evidence as needed. Review imported web text before analysing. Use paste or upload for pages that block access or need JavaScript. Saved evidence is ready for the next job.
2. **Requirements & evidence.** Review and edit the locally extracted requirements. A configured model can interpret unstructured sections. Live investigation uses LangGraph and real local MCP to choose and run evidence tools for groups of related requirements. Open a criterion to inspect the supporting excerpt and ownership.
3. **Review & export.** Confirm your resume identity and candidate statements. Recheck changes and resolve unsupported lines before approving the verified draft. Resume coverage uses the same requirement weights as candidate fit.

Local records are stored under `.private/` by default, including previous runs and retained snapshots. Keep resume inputs, private evidence, credentials and downloaded artifacts outside public Git. ProofCV only prepares files for the candidate.

Local import and structured requirement extraction are available without a key. Live investigation, drafting and verification require a compatible model. Use **Test live provider** under **Model provider** to check structured results and tool calling with synthetic data. Current known limitations: equivalent non-bullet pasted postings can yield zero requirements if AI enrichment fails; the live OpenRouter tool-to-verifier flow has not yet passed. [R4 recovery spec](docs/LIVE_AGENT_RECOVERY.md) is approved and pending; local/stub success is not proof of live model readiness. See the [upgrade contract](docs/INTAKE_AGENT_UPGRADE.md) and [verification results](PROGRESS.md).

## Validate

```powershell
uv run --locked pytest -q
uv run --locked python -m eval.compare_batches --output eval/results/r1-r3-batches.json
uv run --locked python -m eval.run --dataset eval/datasets/heldout --baseline all --output eval/results/run.json
```

Use `--live` on the evaluation command only with an explicitly configured provider and synthetic dataset. This sends the synthetic inputs to that provider and may incur usage charges. The default comparison measures a keyword baseline, a single-prompt contract stub, and ProofCV with a stub model over real local MCP. See [evaluation results](eval/results/run.json) and the [evaluation protocol](docs/EVALUATION.md).

For the synthetic browser test, start the app with a fresh `PROOFCV_DATA_DIR`, then run:

```powershell
playwright-cli -s=proofcv open http://127.0.0.1:8501 --browser=msedge
playwright-cli -s=proofcv run-code --filename=tests/e2e/workbench.js
playwright-cli -s=proofcv close
```

Use `tests/e2e/intake.js` with a separate fresh synthetic store to check uploads, failed optional imports and evidence reuse.

See the [implementation contract](BUILD.md), [UX contract](docs/UX.md), [developer setup](docs/AGENT_TOOLS.md), and [progress log](PROGRESS.md).
