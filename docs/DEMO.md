# ProofCV demonstration guide

**Implementation target.** [936d0fb](https://github.com/kang889/ProofCV/commit/936d0fb194feb45d50aa04cb428d94d551f9d2d3) has two tabs but can still leave only a retry. Follow [I1–I5](../BUILD.md#unified-improvements-implementation-order), the [screen examples](UX.md#improvements) and [implementation map](R11_SOURCES.md#improvements-source-map). Verify the journey below before presenting it.

## Launch locally

Use the locked environment. If dependencies are already installed skip the sync step. Follow [agent setup rules](../AGENTS.md) before installing.

```powershell
uv sync --locked --python 3.13.7
uv run --locked --no-sync streamlit run src/proofcv/ui/app.py
```

Use demo mode with synthetic inputs. The sample simulates model responses and remote GitHub access. Demonstrate actual local MCP calls, SQLite indexing, scoring, verification of the DOCX bytes and frozen-rubric regrade. Keep any scripted public lookups labelled as simulated. Never use demo output to claim live-model quality.

## Start with the no-repository walkthrough

Use the [synthetic 5/7 fixture](EVALUATION.md#improvements-release-gates) through normal Inputs. Leave GitHub blank. In Improvements, show the document observation and **Generate my improvement plan**. Click once. Show why the documented simulator can support a reconciliation exercise, what to implement and how to test it. The result remains 5/7. Repeat with an incomplete evidence check and show that the user can still request this plan directly. With no relevant project show the standalone variant. Label scripted model and lookup responses clearly.

## Separate verified-edit walkthrough

1. **Inputs.** Choose **Try sample (demo)**. The sample uses a synthetic Python resume, a posting asking for Python, SQL and Docker, and a mocked repository with attributable SQL work. One submit grades and investigates. Also test the standard upload route separately. Never ask for the same repository again on Results.
2. **Assessment.** Show the rubric and original resume coverage. The fixture expects Python 2/2, SQL 0/2 and Docker 0/2, totalling 2/6 (33.3%). External work alone earns no points.
3. **Improvements.** On the SQL card, answer the contribution question if asked. Open **View evidence** to inspect the exact source. Review the suggested wording and choose **Add to resume** or **Apply change**. Show the full revised preview, approve explicitly and export. Offer the checked DOCX and show the comparison. With the supported SQL edit the fixture expects 4/6 (66.7%), a change of 33.3 percentage points calculated before rounding. Render actual results. Explain which text changed the SQL grade.
4. **Same page.** Docker still has no demonstrated evidence after a completed search. Choose **Generate my improvement plan** once. Show the first step, estimated effort, expected output and completion check. For example, containerise a small synthetic service and verify it starts and passes a health check from a clean build. If resource search returns nothing, keep the useful task and omit unsupported links. The score stays unchanged. Completed work can later be supplied via **Edit inputs**.

## Recovery rehearsal

- Simulate an expired qualification. The affected card offers **Check model settings**. No application request goes out and no skill deficit is inferred. After a valid check, retry the affected action explicitly.
- Simulate an interrupted evidence lookup. Keep **Generate my improvement plan** primary. **Retry evidence check** is secondary. Demonstrate successful resume-based planning before any retry. Then recover only the failed check, preserving accepted edits and preventing automatic spend.
- Switch tabs, expand a source and return. Confirm no duplicate requests, missing decisions or stale success banners. Test one unresolved requirement at normal zoom using the [single-gap example](UX.md#improvements).
- Run the [focused test matrix](EVALUATION.md#improvements-release-gates). Report mocked and live results separately. Show only safe summary details. Never display raw logs, private evidence or credentials. PDF requires a working LibreOffice installation and successful artifact verification.
