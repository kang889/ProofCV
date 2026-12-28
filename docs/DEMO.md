# ProofCV R11 — hackathon demonstration guide

**Status at [16887a5](https://github.com/kang889/ProofCV/commit/16887a52cffbe7f5e2b40ff45e406ade5ed954ed):** Initial single-submit auto-investigation and three Results tabs implemented. Existing Build skills uses fixed searches/templates and may return no matching public resources. Corrected model-first D3/D4/D5 is planned, not implemented or tested by docs. [BUILD](../BUILD.md#d3--model-first-improvement-planner-with-bounded-research-corrected-contract) and [acceptance](EVALUATION.md#d1d5-release-gates) govern. Historical demo details below are for context only; use actual current controls, do not present planned features as shipped.

## Target demo after corrected D3/D4/D5 (planned)

1. Launch no-key demo via the existing command below. Inputs has a readable resume and job posting plus optional selected public repos. Choose **Try sample (demo)** (explicit synthetic fixture) or upload the provided synthetic file and choose two mocked public repo URLs via the ordinary intake. One submit automatically grades and investigates, same service. Explain demo model responses and remote transports are mocked; actual local MCP, validator, storage, scoring, export and regrade run.
2. Assessment tab: Python/SQL/Docker illustrative frozen rubric, original 2/6 (33.3%). No repeated repository or portfolio forms or required Find evidence buttons. Other criteria outside score and source details collapsed, status/failures honest.
3. Improve resume tab: verified SQL evidence in selected fixture, optionally ask candidate's personal contribution, user answers/skip. Show actual cited change, accept, preview complete document, explicitly approve and export; download checked DOCX. Original 2/6 and revised 4/6 (66.7%) +33.3 pp expected from actual bytes in scripted fixture, not hardcoded or guaranteed for real users.
4. Build skills tab: Docker unresolved, explicitly Get my improvement plan. Show model chooses specific activity first (scripted provider labelled in no-key demo), then optional actual scoped MCP resource research with mock network. Render a Docker practice plan with concrete step/artifact/checks/time and observed source link if available. Explain no repo or search hits needed for plan, private candidate scope separate, no score or claim increase. Show zero-hit test: useful same plan with unverified-reference label and no invented resource. Optional real source search only if actually supported and allowed; never present mock as live. For nontechnical example, use synthetic Hydra-like posting plus simulator context, illustrative reconciliation extension/worksheet, not claimed custody/regulatory qualification.
5. End: show actual safe agent/MCP activity summary only as relevant. The story is “assess what I have, prove what I have done, find what I can build”; not keyword stuffing or a claim of ATS prediction. Verify everyday upload route, no direct seeded approval, and research privacy/failure fixture. No need to expose internal trace or require user to know MCP.

## Earlier baseline and offline reference (historical controls, not current click sequence)

## 1. Launch (no API key needed)

```powershell
uv sync --locked --python 3.13.7
uv run --locked --no-sync streamlit run src/proofcv/ui/app.py
```

The app opens in demo mode by default. **Demo mode uses a local synthetic model stub** — the model
responses are simulated, clearly labelled as such. Everything else is real: the local MCP stdio
transport, the SQLite evidence index, the deterministic scorer, the DOCX render/verify and the
frozen-rubric regrade. No external calls are made.

## 2. One-click demo scenario (recommended for judges)

On **Inputs**, click **Try sample (demo)** (demo mode only). This seeds, through the real service path
and a **mocked, offline GitHub transport** (no public network):

- A synthetic resume (Python experience; no SQL or Docker).
- A synthetic posting requiring **Python**, **SQL** and **Docker**.
- A controlled public GitHub repository containing a SQL file and a **signed commit** attributing that
  work to the demo account. Docker is deliberately left with **no** evidence.

No candidate declaration or profile is pre-seeded to skip review.

You land on **Results** with the original score (2/6 = 33.3%).

### Historical action: **Find evidence and suggest improvements** (initial D1/D2 now auto-investigates; open Improve resume)

The agent autonomously, over the real MCP transport:
- investigates every unmet requirement,
- finds the GitHub-attributed SQL work and, because a resume line needs your own words, **asks you to
  confirm your personal contribution** (the honest clarification pause),
- reports Docker as **not shown in the sources checked** with a practical next step.

Answer the SQL question → a cited, independently verified suggestion appears → **Add to resume** →
**Approve complete resume** → **Approve and export**.

You see **Before 33.3% (2/6) → After 66.7% (4/6)**, regraded from the exported DOCX bytes against the
identical rubric. The change (**+33.3 percentage points**) is computed from underlying points, not by subtracting
rounded percentages. A **Download revised resume (DOCX)** button is offered.

## 3. Manual journey (your own data)

Inputs is one form: upload a resume (PDF/DOCX/TXT), paste a posting, optionally list up to three public
GitHub repos (one per line) and your GitHub username, then **Analyse and improve my resume**. Results
shows the score and the improvement workflow directly — the same single action above.

## 4. What is real vs simulated

| Component | Demo mode | Live mode (`PROOFCV_PROVIDER=openai`) |
|---|---|---|
| Model (classify, investigate tool-choice, draft, verify) | **Simulated** deterministic stub | Real model |
| MCP stdio transport + scoped tools | Real | Real |
| Evidence import and index | Mocked HTTP/GitHub fixture; actual parser/index | Actual user-authorised sources |
| Deterministic scoring + rubric | Real | Real |
| DOCX render + byte verification + frozen-rubric regrade | Real | Real |

The demo proves the end-to-end **pipeline and infrastructure**. It does **not** establish live-model
accuracy — that requires a live run with a configured provider (not performed here, no credits spent).

## 5. Honest limitations

- Live-model drafting/investigation/verification are unvalidated (no paid calls made).
- The legacy portfolio field may still be visible in the current checkout; websites may block automated fetches. It is removed from the approved primary journey.
- PDF export requires a working LibreOffice; only checked artifacts can be offered. DOCX may fail with an explicit error.

## 6. Reproducible evaluation

Offline acceptance (synthetic fixtures, real MCP, mocked HTTP/GitHub, no paid calls):

```powershell
uv run --locked --no-sync pytest -p no:cacheprovider --basetemp .private/pytest `
  tests/integration/test_r11_improve.py tests/integration/test_r11_mcp.py `
  tests/integration/test_r11_e2e.py tests/integration/test_workspace_ui.py `
  tests/integration/test_recovery_ui.py
```

See `PROGRESS.md` for the P0–P6 acceptance matrix and the full-suite result.
