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

Install [LibreOffice](https://www.libreoffice.org/download/download-libreoffice/) for PDF conversion. If the executable is outside the default paths, set `PROOFCV_SOFFICE` to its full path. DOCX and private evidence reports are available when PDF conversion is unavailable. For portfolio URLs, configure `PROOFCV_PORTFOLIO_HOSTS` as a comma-separated HTTPS host allowlist. You can always paste the portfolio text.

## Workflow

1. **Profile.** Upload or paste your master resume. Set your confirmed contact details and choose portfolio, repository and document evidence. Use a reference resume only as a style reference. Re-import a changed source before analysing it again.
2. **Analyse.** Paste the job posting and confirm the extracted requirements. The bounded LangGraph investigator uses local MCP tools to retrieve evidence from the pinned profile snapshot. Open any requirement to see the excerpt, evidence and ownership. Candidate fit measures configured evidence coverage. Eligibility appears separately.
3. **Review & export.** Compare the original and proposed resumes. Confirm candidate statements, remove unsupported lines, and recheck edits. Approve the verified draft before preparing downloads. Resume coverage uses the same requirement weights as candidate fit.

Local records are stored under `.private/` by default, including previous runs and retained snapshots. Keep resume inputs, private evidence, credentials and downloaded artifacts outside public Git. ProofCV only prepares files for the candidate.

## Next development iteration (approved, not implemented)

[Low-friction intake and agentic reliability upgrade](docs/INTAKE_AGENT_UPGRADE.md): unified resume/job upload or paste, public job/portfolio URL import with safe fallback, reusable local evidence, local-first requirement review, and adaptive bounded LangGraph/MCP investigation with independent verification. Real investigation/drafting/verification still require a configured compatible LLM; local import/extraction is not a replacement for the agent. Current baseline behavior is described above. See [UX](docs/UX.md), [evaluation gates](docs/EVALUATION.md) and [progress](PROGRESS.md).

## Validate

```powershell
uv run --locked pytest -q
uv run --locked python -m eval.run --dataset eval/datasets/heldout --baseline all --output eval/results/run.json
```

Use `--live` on the evaluation command only with an explicitly configured provider and synthetic dataset. This sends the synthetic inputs to that provider and may incur usage charges. The default comparison measures a keyword baseline, a single-prompt contract stub, and ProofCV with a stub model over real local MCP. See [evaluation results](eval/results/run.json) and the [evaluation protocol](docs/EVALUATION.md).

For the synthetic browser test, start the app with a fresh `PROOFCV_DATA_DIR`, then run:

```powershell
playwright-cli -s=proofcv open http://127.0.0.1:8501 --browser=msedge
playwright-cli -s=proofcv run-code --filename=tests/e2e/workbench.js
playwright-cli -s=proofcv close
```

See the [implementation contract](BUILD.md), [UX contract](docs/UX.md), [developer setup](docs/AGENT_TOOLS.md), and [progress log](PROGRESS.md).
