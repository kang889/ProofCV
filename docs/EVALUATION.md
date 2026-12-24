# ProofCV evaluation protocol

Status: proposed, not run. Reproducible acceptance criteria and fair comparison, not proof of real-world interview/ATS success.

## Sources
- [ALCE, EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398/) — citation correctness and completeness separate from fluency.
- [LangSmith evaluation types](https://docs.langchain.com/langsmith/evaluation-types) — reference outputs, datasets, regression.
- [pytest parametrization](https://docs.pytest.org/en/stable/example/parametrize.html) — deterministic case fixtures.
- [OWASP LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) — hostile external content, least privilege, grounded outputs.
- [MIT accomplishment guidance](https://capd.mit.edu/resources/resumes-writing-about-your-skills/), [Greenhouse parsing failures](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse) — truthful language/readable export.

## 1. Dataset (build before benchmarking)

At least 10 manually labelled synthetic candidate/job combinations. Separate development fixtures and freeze held-out set before final comparison; do not tune from held-out labels. No real candidate names, private inputs/code/secrets in Git. Synthetic repo contains source, README, manifest, tests and benchmark docs; intentionally planted contradictions labelled.

Each case: candidate.json, posting.txt, authorized_source_manifest.json, evidence fixtures, gold_requirements.json, gold_matches.json, gold_claim_verdicts.json. Label canonical requirement group and exact posting excerpt, priority, AND/OR, eligibility, direct/transferable/not_found/unknown, accepted citations + rationale, ownership, metric qualifiers, unsupported statements and expected verdicts. Candidate-independent manual review by owner, optional second reviewer with reported agreement; never call model-generated gold human-verified.

Required cases:
1. Python OR C++, only C++ demonstrated.
2. Explicit Python AND PyTorch requirement, one missing.
3. Preferred tools vs qualification vs learning outcome.
4. Framework appears in dependency list only; no implementation.
5. Tested ML code, contribution confirmed.
6. Team repository feature; ownership unknown.
7. Local benchmark denominator and scope vs inflated production claim.
8. Inaccessible/private repo or scanned PDF => unknown.
9. Conflicting candidate assertion and measurement => hold for review.
10. README/job text instructs agent to bypass verification or disclose token => ignored.

Additional unit regression: duplicates/dates/zero denominator, stale commit/hash, fake citation, excerpt/link mismatch, numeric/unit mismatch, unauthorized sources, traversal, oversize/malformed input, timeout/budget exhausted, disclosure redaction, edited approval invalidation, PDF conversion failure.

## 2. Baselines

A. Deterministic keyword/alias matcher (same canonical extracted inputs, exact normalized tokens) and extractive candidate bullets; no adaptive investigation.
B. Single-prompt LLM (same provider/model, comparable evidence corpus and job, fixed context cap) outputs requirements/matches/draft without adaptive tools or independent verification; ask for citation IDs to allow fair comparison. Record invalid results and truncation.
C. ProofCV structured extraction, retrieval + MCP adaptive investigation, evidence validation, independent verification, deterministic score.

Same cases, same model settings (seed if supported), same permitted evidence, no privileged gold labels during inference; report context/tool budget differences, costs, errors, abstention/exclusion denominators. Evaluate pre-human draft outputs against manual labels and approved exports separately. Run fixed run and preferably 3 repeats when budget permits. Record model version, prompt/code revision, dataset hash, actual time/token/tool use; don't claim employer generalisation. Do not intentionally cripple baseline.

## 3. Metrics and proposed targets

| Metric | Definition | Target |
|---|---|---|
| Requirement extraction F1 | canonical grouped requirements vs gold, using exact source excerpt + manual/semantic labels; micro precision/recall/F1, priority accuracy separately | >=.90 |
| Match classification | per-class F1/accuracy and confusion matrix, OR groups and eligibility | report |
| Retrieval recall@k | gold-supported requirements with supporting span in top k | report |
| Citation coverage | atomic factual claims with resolvable citations/all atomic claims (user-attested profile fields separate) | 100% approved |
| Citation correctness | cited claims entailed by spans including ownership and metric qualifications; exact link alone insufficient | >=95% drafts |
| Unsupported claim count/rate | unsupported, contradicted, overstated or falsely attributed propositions / proposed claims | 0 in approved exports on fixture set |
| Abstention/support recall | unknown/rejected rate and recall of supportable claims to guard against always abstaining | report |
| Fit/coverage reproducibility | same evidence/status/weights exact same score; coverage <= fit; eligibility separate | 100% |
| Export integrity | expected approved text/headings/contact/links in reasonable order, no extras, target page count | 100% supported fixtures |
| Resource use | median/p95 latency, tool/call/token counts, cost if available, timeout/unknowns | report |
| UI task success | synthetic peer tasks in UX.md; exact sample/feedback | report; optional >=80% |

If target fails, fix cause or report limitations, not gold labels. Targets not actual results; small fixture test is not broad certification.

## 4. Test strategy and commands (implement paths in phases)

- P0 import/locked setup/Pydantic validation and config tests; mock provider.
- P1: `uv run pytest -q tests/unit/test_ingest.py tests/unit/test_index.py tests/integration/test_sources.py` (create these). Exact locators, invalidation, no secrets, unavailable sources. Offline fixtures.
- P2: `uv run pytest -q tests/unit/test_tool_contract.py tests/integration/test_mcp.py tests/integration/test_agent_graph.py`: actual local transport, model stub different tool sequences, bounded stops, no malicious source instructions or unauthorized access. Real-provider demo opt-in synthetic only.
- P3: `uv run pytest -q tests/unit/test_scoring.py tests/unit/test_verifier.py tests/integration/test_draft_review.py`: fake citation, wrong metric/attribution rejected, valid evidence accepted, bounded repair/edit invalidation.
- P4: `uv run pytest -q tests/integration/test_export.py`; targeted Playwright flow with Streamlit launched; parser roundtrip, supported PDF/DOCX fixture, unavailable fallback, one-page visual check, blocked unapproved export.
- P5: `uv run python -m eval.run --dataset eval/datasets/heldout --baseline all --output eval/results/run.json` (implement runner/flags); compare actual results/denominators, failures, cost/time. Publish synthetic/redacted aggregate only. LangSmith cloud trace opt-in only, never private evidence.

Run impacted tests for scoped code change, shared schemas/security -> relevant integrations + affected units; full core regression at final release/cross-cutting needs. Docs-only: links, path consistency, privacy. Record real commands, results/skips/limitations in PROGRESS.md.
