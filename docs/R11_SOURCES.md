# R11 source-to-code ledger

Use with [R11](R11_MVP.md). Each row names existing ProofCV implementation points and the upstream pattern to adapt. Links are references, not instructions to copy an application, install packages, import private data or change versions. New orchestration, mappings and checks are project-specific integration work. If a change has no matching row, first add an actual source, exact local integration point and a corresponding test. Preserve licence notices for reused code. Product choices such as question count, caps, visual hierarchy and approval semantics are design decisions, not claims about the libraries or winners.

## Locked foundation

[pyproject.toml](../pyproject.toml) and [uv.lock](../uv.lock) govern. Python 3.13, LangGraph 1.0.10, LangChain 1.2.10, langchain-openai 1.8.11, MCP 1.26.0, Pydantic 2.12.5, Streamlit 1.55.0, HTTPX 0.28.1, python-docx 1.2.0, pypdf 6.7.4, trafilatura 2.4.0, pytest 9.0.2. Check installed signatures before using examples from moving upstream docs. Keep the official configured provider and qualification check. No need to replace the provider, add a chat framework or introduce an external search service.

## P0 — Baseline

| Change | Extend here | Reference and use |
|---|---|---|
| Job-only classification, type-specific assessment, exact identifiers, errors and retries | [job_segments](../src/proofcv/workflow/job_segments.py), [requirements](../src/proofcv/workflow/requirements.py) `ClassificationWire`, [service](../src/proofcv/workflow/service.py) `with_extraction`, [grade](../src/proofcv/workflow/grade.py) `parse_grades` | [Pydantic strict mode](https://docs.pydantic.dev/latest/concepts/strict_mode/), [LangChain structured output](https://docs.langchain.com/oss/python/langchain/structured-output), [R10 A1–A5](R10_ASSESSMENT_POLICY.md). Preserve the existing provider's wire-schema adapters. Application code must also validate set equality and semantic support. |
| Numeric, qualitative, pending and N/A states | [scoring](../src/proofcv/workflow/scoring.py) `weight`, `rubric_rows`, [graph](../src/proofcv/workflow/graph.py) `combine`, [existing fixtures](../tests/unit/test_r10_assessment.py) | Use this repo's versioned [R10 policy](R10_ASSESSMENT_POLICY.md) and [rubric tests](../tests/unit/test_rubric_scoring.py) as the authoritative product math. No external hiring model. |
| Protect every outbound observation | [provider](../src/proofcv/workflow/provider.py) `clean`, `messages`, `turn`, [grade](../src/proofcv/workflow/grade.py) `follow_up`, [investigate](../src/proofcv/workflow/investigate.py) `clean_result` (adapt its allowlist and extend cleaning beyond text) | [OWASP prompt injection prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html), [MCP tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools). Validate tool input and output independently of model instructions. |

## P1 — State, accounting and orchestration

| Change | Extend here | Reference and use |
|---|---|---|
| Revisioned records and idempotent attempts | [schemas](../src/proofcv/schemas.py) `Record`, `Run`, `Draft`, [storage](../src/proofcv/storage.py) `initialize`, `save_run`, `claim_model_attempt`, `claim_tool_attempt` | [SQLite transactions](https://www.sqlite.org/lang_transaction.html), [Python sqlite3](https://docs.python.org/3.13/library/sqlite3.html). Conditional writes, uniqueness, checked row counts and rollback. Test upgrade and reopen. |
| Conditional graph and durable pauses | [grade_graph](../src/proofcv/workflow/grade.py), [state errors](../src/proofcv/workflow/state.py), [budget](../src/proofcv/workflow/budget.py), [provider](../src/proofcv/workflow/provider.py) `attach_budget`, [settings and caps](../src/proofcv/config.py), [original run creation](../src/proofcv/workflow/grade.py) `start_grade` | [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api), [workflows and agents](https://docs.langchain.com/oss/python/langgraph/workflows-agents). Reuse graph nodes and conditional edges. Persist state explicitly across invocations. Adapt per-run reservations to the family of runs; keep [historical ledger](../src/proofcv/workflow/ledger.py) untouched. |

## P2 — Inputs and versions

| Change | Extend here | Reference and use |
|---|---|---|
| Resume, posting, portfolio, declarations | [intake](../src/proofcv/ingest/intake.py) `import_input`, [documents](../src/proofcv/ingest/documents.py) `document_blocks`, [web](../src/proofcv/ingest/web.py) `safe_url`, `download`, `parse_page` | [pypdf text limitations](https://pypdf.readthedocs.io/en/stable/user/extract-text.html), [web fixtures](../tests/unit/test_web_import.py), [input tests](../tests/unit/test_intake.py). Keep the existing pinned HTTPS transport, offer a readable replacement when extraction fails. |
| Profile picker, selected public repos, snapshot contents and limits | [github](../src/proofcv/ingest/github.py) `snapshot`, `allowed_path`, `repo_blocks`, [source tests](../tests/integration/test_sources.py) | GitHub REST [list user repositories](https://docs.github.com/en/rest/repos/repos#list-repositories-for-a-user), [trees](https://docs.github.com/en/rest/git/trees), [contents](https://docs.github.com/en/rest/repos/contents), [errors](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api). Use the resolved commit ref throughout. |
| Personal contribution vs project functionality | [contribution_blocks](../src/proofcv/ingest/github.py), [EvidenceTools](../src/proofcv/evidence/tools.py) `get_contribution_evidence` | GitHub [list/get commits](https://docs.github.com/en/rest/commits/commits). Existing signed-account checks sample three commits and list changed paths. Extend to a bounded relevant diff with hash and locator, or request clarification. A verified signature alone cannot prove the candidate's exact role. |

## P3 — Bounded discovery and guidance

| Change | Extend here | Reference and use |
|---|---|---|
| Retrieve, rank and cite actual spans | [index](../src/proofcv/evidence/index.py) `search`, `valid`, `read_span`, [investigate](../src/proofcv/workflow/investigate.py) `alternatives`, `shortlist` | [SQLite FTS5](https://www.sqlite.org/fts5.html) MATCH and bm25 already exist. Reuse filtered retrieval with small tested aliases. Ranking is not a verdict. |
| Genuine tool choice and correlated response | [server](../src/proofcv/evidence/mcp_server.py), [client](../src/proofcv/evidence/mcp_client.py), [tools](../src/proofcv/evidence/tools.py), [grade transport test](../tests/integration/test_grade_mcp.py) | [MCP Python SDK 1.26.0](https://pypi.org/project/mcp/1.26.0/), [tools specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools), [existing native path](../tests/integration/test_grade_native.py). Adapt FastMCP registration, stdio session, typed calls and tool-result IDs. |
| Question, declaration or practice task | [drafting](../src/proofcv/workflow/drafting.py) `attest`, [intake](../src/proofcv/ingest/intake.py), [schema](../src/proofcv/schemas.py) `SourceType.CONFIRMATION` | Use [Streamlit forms](https://docs.streamlit.io/develop/api-reference/execution-flow/st.form) for explicit submission. Curate skill references, e.g. [SQL joins](https://www.postgresql.org/docs/current/tutorial-join.html) or [API tests](https://fastapi.tiangolo.com/tutorial/testing/). Map to a concrete artifact, never mark a task itself as evidence. |

## P4 and P5 — Approval, document generation and comparison

| Change | Extend here | Reference and use |
|---|---|---|
| Changes, edits, independent verification, one repair | [drafting](../src/proofcv/workflow/drafting.py) `ProposalWire` and `revise`, [verify](../src/proofcv/workflow/verify.py) `verification_input` and `verify_claims`, [literals](../src/proofcv/workflow/literals.py), [measurements](../src/proofcv/workflow/measurements.py) | [LangGraph evaluator-optimizer](https://docs.langchain.com/oss/python/langgraph/workflows-agents), [verifier fixtures](../tests/unit/test_verifier.py), [literal tests](../tests/unit/test_literals.py). Keep verification context independent from generation and check data locally. |
| Review, compare, revoke stale approval | [verify](../src/proofcv/workflow/verify.py) `review_event`, `approval_digest`, `approve`, `validate_export`, [review tests](../tests/integration/test_draft_review.py) | [difflib](https://docs.python.org/3.13/library/difflib.html) for plain-text differences, [SQLite](https://www.sqlite.org/lang_transaction.html) for commit boundaries. No untrusted HTML diff. |
| Complete preview and checked files | [docx](../src/proofcv/export/docx.py), [pdf](../src/proofcv/export/pdf.py), [checks](../src/proofcv/export/checks.py), [audit](../src/proofcv/export/audit.py), [export tests](../tests/integration/test_export.py) | [python-docx](https://python-docx.readthedocs.io/en/latest/user/quickstart.html), [pypdf extraction](https://pypdf.readthedocs.io/en/stable/user/extract-text.html). Reuse local conversion and text/link/order validation. Keep the report separate. |
| Frozen comparison | [document_blocks](../src/proofcv/ingest/documents.py), [resume_snapshot and run_grade](../src/proofcv/workflow/grade.py), [rubric_rows](../src/proofcv/workflow/scoring.py) | [grade flow tests](../tests/integration/test_grade_flow.py) and [complete document tests](../tests/integration/test_complete_resume.py). Adapt round trip, freeze rubric and join rows by ID. |

## P6 — UI, tests and evaluation

- Extend [app](../src/proofcv/ui/app.py), [results](../src/proofcv/ui/results.py) and [model panel](../src/proofcv/ui/provider.py). Follow Streamlit's [1.55 row selection](https://docs.streamlit.io/1.55.0/develop/api-reference/data/st.dataframe), [widget lifecycle](https://docs.streamlit.io/develop/concepts/architecture/widget-behavior), [forms](https://docs.streamlit.io/develop/api-reference/execution-flow/st.form) and [download button](https://docs.streamlit.io/develop/api-reference/widgets/st.download_button). Reuse forms for atomic review submission; place download controls outside forms.
- Use [W3C reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) and [feedback guidance](https://www.w3.org/WAI/tutorials/forms/notifications/) to verify legibility, errors and recovery. Follow [repo AppTests](../tests/integration/test_workspace_ui.py), [AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest), [Playwright CLI](https://github.com/microsoft/playwright-cli), [pytest parametrization](https://docs.pytest.org/en/stable/how-to/parametrize.html) and [HTTPX MockTransport](https://www.python-httpx.org/advanced/transports/).
- Adapt [evaluation harness](../eval/run.py) with a distinct R11 mode; preserve historical outputs. Use [precision/recall definitions](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.precision_recall_fscore_support.html) as formulas only. No scikit-learn dependency.

## Product precedents

These are examples of useful behavior. They supply neither implementation code nor evidence of causal judging weights. Use the source rows above for engineering.

- [Taiwan Microsoft Agentic AI](https://www.ithome.com.tw/pr/172820) — CAIRGO, DataBot, Far EasTone and Akashic motivate low-friction intake, controlled tools, grounded answers and document output (P0–P5).
- [Taiwan 1111 winning team](https://news.pchome.com.tw/science/technice/20260802/index-78566770921573338005.html) — use related concepts to retrieve missed evidence. Their geographic expansion is an analogy, not a qualification rule (P3).
- [Hong Kong Sidekick](https://hong-kong.aitinkerers.org/hackathons/h_5fqVrXbED6w/showcase) and [HKUST Firebird](https://hkust.edu.hk/boundless/article/building-what-runs-how-hkust-firebird-hackathon-shapes-future-ai) — usable drafts, focused risk review and simple interaction (P3–P6). One optional question is our design adaptation.
- [Seoul SeSAC](https://it.donga.com/109877/) and [Work24](https://news2day.co.kr/article/20261127500283) — explain a posting and give candidates an actionable next step (P3, P6).
- [PROXY](https://devpost.com/software/proxy-agentic-ai-for-consumer-justice) — bounded correction with deterministic source checks (P4). [Talentbank](https://www.talentbank.io/hackathon/) — product usability, coherent integration and end-to-end demonstration (P6).
