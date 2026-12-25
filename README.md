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
2. **Requirements & evidence.** Review and save the locally extracted requirements. Use the saved posting to classify or ignore ambiguous segments, or request AI interpretation when the model is ready. Live investigation uses LangGraph and local MCP to choose whether to search, read or inspect sources before assessing groups of related requirements. Open a criterion to inspect the supporting excerpt and ownership.
3. **Review & export.** Confirm your resume identity and candidate statements. Recheck changes and resolve unsupported lines before approving the verified draft. Resume coverage uses the same requirement weights as candidate fit.

Local records are stored under `.private/` by default, including previous runs and retained snapshots. Keep resume inputs, private evidence, credentials and downloaded artifacts outside public Git. ProofCV only prepares files for the candidate.

Local import, requirement extraction and review work without a key. Live OpenRouter investigation, drafting and verification require an exact free model ID in `PROOFCV_MODEL` and a current **Test live model** result under **Live model**. The check uses synthetic evidence, production tool schemas, local MCP and independent verification. OpenRouter requests require compatible parameters, zero prices and an exact free route. If a provider request fails, the saved posting, reviewed requirements and completed evidence remain available.

**Current known limitation:** the free routes did not pass the complete real-model assessment, verification and export gate. The owner approved [R5 direct OpenAI migration](docs/LIVE_PROVIDER_MIGRATION.md) (GPT-6.1 Terra, low reasoning, Responses API + native structured output) as the next priority, pending implementation. Simply changing the model name is not enough: the current CLI only accepts OpenRouter and the provider integration needs compatibility changes. Do not rerun random free-model experiments as the acceptance target. An official OpenAI API key and explicit paid-test authorization will be needed for R5; free/demo remain separate. See [actual progress](PROGRESS.md#r4-live-synthetic-results).

The following is the existing **legacy free route** diagnostic command, not proof that the route works. Replace the model only with an advertised exact free ID if explicitly testing that branch.

```powershell
uv run --locked python -m proofcv.live_check --model 'nvidia/nemotron-3.5-lightning:free' --full --repeat 2
```

The default remote request limit is 20 seconds. For a slow route, `PROOFCV_REQUEST_SECONDS` accepts 20–60 in the local `.env`. The investigation still has a separate overall limit.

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
