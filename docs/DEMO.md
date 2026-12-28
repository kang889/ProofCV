# ProofCV R11 — hackathon demonstration guide

ProofCV grades a resume against one job posting, then runs a genuine agentic workflow that
investigates your authorised evidence, drafts cited resume improvements, independently verifies
them, exports a checked document and regrades it against the original frozen rubric.

Two screens only: **Inputs** and **Results**.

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

### Then click ONE button: **Find evidence and suggest improvements**

The agent autonomously, over the real MCP transport:
- investigates every unmet requirement,
- finds the GitHub-attributed SQL work and, because a resume line needs your own words, **asks you to
  confirm your personal contribution** (the honest clarification pause),
- reports Docker as **not shown in the sources checked** with a practical next step.

Answer the SQL question → a cited, independently verified suggestion appears → **Add to resume** →
**Approve complete resume** → **Approve and export**.

You see **Before 33.3% (2/6) → After 66.7% (4/6)**, regraded from the exported DOCX bytes against the
identical rubric. The change (**+33.3 points**) is computed from underlying points, not by subtracting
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
| Evidence import (web fetch, GitHub REST, parsing, FTS index) | Real | Real |
| Deterministic scoring + rubric | Real | Real |
| DOCX render + byte verification + frozen-rubric regrade | Real | Real |

The demo proves the end-to-end **pipeline and infrastructure**. It does **not** establish live-model
accuracy — that requires a live run with a configured provider (not performed here, no credits spent).

## 5. Honest limitations

- Live-model drafting/investigation/verification are unvalidated (no paid calls made).
- Real portfolio sites often block automated fetches (robots/JS/login); the app surfaces a clear
  error and asks you to paste the text — this is by design, not a failure.
- PDF export requires a working LibreOffice; DOCX is always produced and checked.

## 6. Reproducible evaluation

Offline acceptance (synthetic fixtures, real MCP, mocked HTTP/GitHub, no paid calls):

```powershell
uv run --locked --no-sync pytest -p no:cacheprovider --basetemp .private/pytest `
  tests/integration/test_r11_improve.py tests/integration/test_r11_mcp.py `
  tests/integration/test_r11_e2e.py tests/integration/test_workspace_ui.py `
  tests/integration/test_recovery_ui.py
```

See `PROGRESS.md` for the P0–P6 acceptance matrix and the full-suite result.
