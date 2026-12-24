import asyncio
from urllib.parse import urlsplit

import streamlit as st

from proofcv.evidence.index import authorized_sources, read_span
from proofcv.export.audit import export
from proofcv.export.docx import sections
from proofcv.ingest.documents import IngestError
from proofcv.ingest.github import snapshot
from proofcv.ingest.portfolio import fetch
from proofcv.ingest.profile import add_document
from proofcv.schemas import Category, Criterion, Profile, SourceType, Status, Verdict
from proofcv.workflow.drafting import attest, generate, revise
from proofcv.workflow.graph import investigate
from proofcv.workflow.requirements import normalize
from proofcv.workflow.scoring import score_run, weight
from proofcv.workflow.service import demo_run, provider_for, start_run
from proofcv.workflow.state import WorkflowError
from proofcv.workflow.verify import approve, validate_export

UPLOAD_TYPES = ["docx", "pdf", "txt", "md", "csv", "json"]


def go(stage):
    st.session_state["next_stage"] = stage
    st.rerun()


def value(text):
    return str(text or "").strip()


def public_url(text):
    if text:
        parts = urlsplit(text)
        if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
            raise ValueError("Use an HTTPS link without embedded credentials.")
    return text


def profile_view(store, settings, profile):
    st.header("Profile")
    if settings.provider == "demo" and not profile:
        if st.button("Load synthetic example"):
            asyncio.run(demo_run(store, settings))
            go("Analyse")
    existing = store.sources(profile.sources) if profile else []
    optional = {item.source_id: item for item in existing if item.source_type != SourceType.RESUME}
    key = profile.version if profile else "new"
    with st.form(f"profile-{key}"):
        name = st.text_input("Full name", value=profile.name if profile else "", max_chars=120)
        contact = st.text_input("Contact line", value=profile.contact if profile else "", max_chars=180)
        links = st.text_input("Public profile links (comma separated)",
                              value=", ".join(map(str, profile.links)) if profile else "")
        resume = st.file_uploader("Master resume", type=["docx", "pdf", "txt"])
        pasted = st.text_area("Master resume text", value=profile.original if profile else "",
                              help="Paste text here if a document is unavailable or scanned.")
        with st.expander("Portfolio and supporting evidence"):
            retained = st.multiselect("Keep these saved sources", options=list(optional),
                                      default=list(optional), format_func=lambda item: optional[item].title)
            portfolio = st.text_area("Portfolio text", max_chars=50_000)
            portfolio_url = st.text_input("Public portfolio URL", max_chars=500)
            repos = st.text_input("GitHub repositories (owner/repo, comma separated)")
            account = st.text_input("My confirmed GitHub account (optional)",
                                    value=profile.github_account if profile else "",
                                    help="Use this only for an account you own. ProofCV checks signed commits.")
            refresh = st.checkbox("Refresh retained GitHub repositories")
            docs = st.file_uploader("Supporting documents", type=UPLOAD_TYPES, accept_multiple_files=True)
            reference = st.file_uploader("Reference resume (style only)", type=["docx", "pdf", "txt"])
            fonts = ("Calibri", "Times New Roman")
            font = st.selectbox("Resume typography", fonts,
                                index=fonts.index(profile.resume_font) if profile else 0)
            declaration = st.text_area("Candidate declaration",
                                       help="Describe your specific contribution or an eligibility fact you attest to.",
                                       max_chars=15_000)
        save = st.form_submit_button("Save profile and continue", type="primary")

    if existing:
        st.subheader("Sources")
        for item in existing:
            st.text(f"{item.title} · {item.access_state.replace('_', ' ').capitalize()}")
            if item.notice:
                st.caption(item.notice)
    if not save:
        return
    try:
        header = Profile(name=name.strip(), contact=contact.strip(), github_account=account.strip(), resume_font=font,
                         links=tuple(public_url(link.strip()) for link in links.split(",") if link.strip()))
        if len(pasted) > 100_000 or len(docs) > 12:
            raise IngestError("Limit pasted resume text to 100,000 characters and supporting files to 12.")
        requested = {repo.strip() for repo in repos.split(",") if repo.strip()}
        retained_repos = {optional[key].title for key in retained if optional[key].source_type == SourceType.REPO}
        refresh = refresh or bool(profile and profile.github_account != header.github_account)
        if len(requested | retained_repos) > 5:
            raise IngestError("Select up to five repositories.")
        sources = [optional[key] for key in retained if not (
            optional[key].source_type == SourceType.REPO and (refresh or optional[key].title in requested)
        )]
        original = pasted
        if resume:
            item, original = add_document(store, resume.name, resume.getvalue(), SourceType.RESUME)
            sources.append(item)
            if item.notice and pasted.strip():
                fallback, original = add_document(store, "Pasted resume.txt", pasted.encode(), SourceType.RESUME)
                sources.append(fallback)
        elif profile and pasted == profile.original:
            sources.extend(item for item in existing if item.source_type == SourceType.RESUME)
        elif pasted.strip():
            item, original = add_document(store, "Pasted resume.txt", pasted.encode(), SourceType.RESUME)
            sources.append(item)
        for text, title, kind in ((portfolio, "Pasted portfolio.txt", SourceType.PORTFOLIO),
                                  (declaration, "Candidate declaration.txt", SourceType.CONFIRMATION)):
            if text.strip():
                sources.append(add_document(store, title, text.encode(), kind)[0])
        if portfolio_url.strip():
            url = public_url(portfolio_url.strip())
            sources.append(add_document(store, "Public portfolio.txt", fetch(url, settings.portfolio_hosts),
                                        SourceType.PORTFOLIO, locator=url, public=True)[0])
        for upload, kind in [(doc, SourceType.DOCUMENT) for doc in docs] + (
            [(reference, SourceType.REFERENCE)] if reference else []
        ):
            sources.append(add_document(store, upload.name, upload.getvalue(), kind)[0])
        token = settings.github_token.get_secret_value() if settings.github_token else ""
        with st.spinner("Saving selected sources…"):
            for repo in sorted(requested | (retained_repos if refresh else set())):
                sources.append(snapshot(store, repo, token, account=header.github_account))
        chosen = tuple(dict.fromkeys(item.source_id for item in sources))
        if len(chosen) > 30:
            raise IngestError("Keep at most 30 sources in this profile.")
        if not chosen:
            raise IngestError("Add a master resume or candidate declaration before continuing.")
        updated = header.model_copy(update={"sources": chosen, "original": original})
        if not profile or updated.model_dump(exclude={"version"}) != profile.model_dump(exclude={"version"}):
            store.save_profile(updated)
        if any(item.notice for item in sources):
            st.session_state["source_warning"] = "Some sources need attention. Review source status under Profile."
        go("Analyse")
    except (ValueError, OSError) as exc:
        st.error(str(exc) if isinstance(exc, IngestError) else
                 "Check the profile name, contact, links and selected sources, then try again.")


def evidence_box(store, run, ids):
    if not ids:
        st.caption("No cited evidence.")
    for key in dict.fromkeys(ids):
        found = read_span(store, run.run_id, key)
        if not found:
            st.warning("This evidence is no longer available for the pinned run.")
            continue
        source, span = found
        st.text(f"{source.title} · {span.locator}")
        st.caption(f"{source.source_type.value.replace('_', ' ').capitalize()} · "
                   f"{span.evidence_kind.value.replace('_', ' ')} · {source.privacy}")
        st.text(span.excerpt, width="stretch")
        if span.link and source.privacy == "public":
            st.link_button("Open pinned source", str(span.link))


def requirements_form(store, settings, profile, run, posting):
    rows = [{"Criterion": row.label, "Category": row.category.value, "Group": row.operator,
             "Alternatives": " | ".join(row.alternatives), "Priority": row.priority,
             "Minimum": row.minimum, "Score responsibility": row.score_responsibility, "Posting excerpt": row.excerpt}
            for row in run.requirements]
    with st.form(f"requirements-{run.run_id}"):
        edited = st.data_editor(
            rows, width="stretch", hide_index=True, num_rows="dynamic",
            column_config={
                "Criterion": st.column_config.TextColumn(required=True),
                "Category": st.column_config.SelectboxColumn(options=[item.value for item in Category], required=True),
                "Group": st.column_config.SelectboxColumn(options=["single", "AND", "OR"], required=True),
                "Priority": st.column_config.SelectboxColumn(options=["standard", "high", "ambiguous"]),
                "Score responsibility": st.column_config.CheckboxColumn(),
                "Posting excerpt": st.column_config.TextColumn(required=True),
            },
        )
        confirmed = st.form_submit_button(
            "Confirm and investigate" if run.status == "extracted" else "Confirm changes and investigate", type="primary",
        )
    if confirmed:
        try:
            if not edited or len(edited) > 24:
                raise WorkflowError("Review between 1 and 24 requirements.")
            criteria = tuple(Criterion(
                label=value(row.get("Criterion")), excerpt=value(row.get("Posting excerpt")),
                category=row.get("Category"), operator=row.get("Group"),
                alternatives=tuple(value(item) for item in value(row.get("Alternatives")).split("|") if value(item)),
                priority=row.get("Priority") or "standard", minimum=value(row.get("Minimum")),
            ) for row in edited)
            scored = {value(row.get("Criterion")).casefold() for row in edited if row.get("Score responsibility")}
            reviewed = tuple(row.model_copy(update={"user_reviewed": True,
                                                    "score_responsibility": row.label.casefold() in scored})
                             for row in normalize(posting, criteria))
            run = run.model_copy(update={"requirements": reviewed, "status": "extracted", "matches": (), "trace": ()})
            store.save_run(run)
            progress = st.progress(0, text="Investigating selected sources…")
            provider = provider_for(settings, profile)
            result = asyncio.run(investigate(
                store, run, provider, lambda done, total: progress.progress(
                    done / total, text=f"Investigated {done} of {total} requirements"),
            ))
            store.save_run(result)
            st.rerun()
        except WorkflowError as exc:
            st.error(str(exc))
        except ValueError:
            st.error("Check the categories, alternate groups and exact posting excerpts.")
        except Exception:
            st.error("Local evidence investigation failed. Check the configured provider and retry.")


def print_fit(scores):
    if scores.fit is None:
        st.write("**Candidate fit** · Not applicable")
    else:
        st.write(f"**Candidate fit** · {scores.fit:.1f}%")
        st.write(f"{scores.fit_points:g} of {scores.denominator} weighted evidence points. "
                   "Required: 2. Preferred: 1. Direct: 1. Transferable: 0.5.")
    if scores.counts:
        st.caption(" · ".join(f"{status.replace('_', ' ').capitalize()} {count}"
                              for status, count in scores.counts.items()))
    if scores.eligibility:
        st.write("**Eligibility**")
        for label, status in scores.eligibility.items():
            st.text(f"{label} · {status.capitalize()}")


def analyse_view(store, settings, profile, current):
    st.header("Analyse")
    if warning := st.session_state.pop("source_warning", None):
        st.warning(warning)
    run, posting, draft = current or (None, "", None)
    posting_url = next(
        (source.locator for source in authorized_sources(store, run.run_id)
         if source.source_type == SourceType.JOB),
        "",
    ) if run else ""
    with st.form(f"job-{run.run_id if run else profile.version}"):
        text = st.text_area("Job description", value=posting, max_chars=20_000, height=150)
        url = st.text_input("Posting URL (optional)", value=posting_url, max_chars=500,
                            help="Saved with the analysis. Paste the listing text above to extract requirements.")
        extract_clicked = st.form_submit_button("Extract requirements", type="primary" if run is None else "secondary")
    if extract_clicked:
        try:
            with st.spinner("Extracting requirements…"):
                asyncio.run(start_run(store, profile, text, settings, url=public_url(url.strip())))
            st.rerun()
        except WorkflowError as exc:
            st.error(str(exc))
        except Exception:
            st.error("Could not extract requirements. Check the posting and provider configuration.")
        return
    if run is None:
        return
    st.subheader("Requirements to confirm" if run.status == "extracted" else "Requirements")
    if not run.requirements:
        if settings.provider == "demo":
            st.warning("Use bullets under Requirements or Responsibilities, or lines like ‘Required: Python’ in demo mode.")
        else:
            st.warning("No requirements extracted. Paste the posting’s qualifications or responsibilities and try again.")
        return
    if run.status in {"investigated", "review", "approved", "exported"}:
        with st.expander("Edit requirements"):
            requirements_form(store, settings, profile, run, posting)
    else:
        requirements_form(store, settings, profile, run, posting)
    if not run.matches:
        return
    st.subheader("Evidence and gaps")
    print_fit(score_run(store, run, draft))
    by_id = {item.requirement_id: item for item in run.matches}
    status_filter = st.selectbox("Filter by status", ["All", "Direct", "Transferable", "Not found", "Unknown", "Conflict"])
    visible = []
    table = []
    for row in run.requirements:
        match = by_id[row.requirement_id]
        status = "Conflict" if match.ownership == "conflict" else match.status.value.replace("_", " ").capitalize()
        if status_filter == "All" or status == status_filter:
            visible.append(row)
            table.append({"Requirement": row.label, "Status": status, "Weight": weight(row),
                          "Evidence": len(match.span_ids), "Gap": match.gap})
    if table:
        st.dataframe(table, width="stretch", hide_index=True)
        chosen = st.selectbox("Inspect a requirement", visible, format_func=lambda row: row.label)
        match = by_id[chosen.requirement_id]
        st.text(chosen.excerpt)
        st.text(f"{chosen.category.value.replace('_', ' ').capitalize()} · Weight {weight(chosen)}")
        if chosen.minimum:
            st.text(f"Explicit minimum · {chosen.minimum}")
        st.text(f"{match.rationale} Ownership: {match.ownership.value.replace('_', ' ')}.")
        if len(match.alternatives) > 1:
            for label, item in match.alternatives.items():
                st.text(f"{label} · {item.status.value.replace('_', ' ').capitalize()}")
        evidence_box(store, run, list(match.span_ids))
    else:
        st.info("No requirements have this status.")
    with st.expander("Investigation trace"):
        labels = {row.requirement_id: row.label for row in run.requirements}
        for event in run.trace:
            detail = event.get("action") or event.get("stop", "")
            st.text(f"{labels[event['requirement_id']]} · {detail.replace('_', ' ')}")
    if draft:
        if st.button("Open draft", type="primary"):
            go("Review & export")
    elif st.button("Generate resume", type="primary"):
        try:
            with st.spinner("Drafting and independently checking each line…"):
                reviewed, draft = asyncio.run(generate(store, run, provider_for(settings, profile)))
                store.save_run(reviewed, draft=draft)
            go("Review & export")
        except Exception:
            st.error("Could not draft a resume from this run. Check the configured provider and try again.")


def save_draft(store, run, draft, status="review"):
    st.session_state.pop("export", None)
    store.save_run(run.model_copy(update={"status": status}), draft=draft)
    st.rerun()


def review_view(store, settings, profile, current):
    st.header("Review & export")
    if not current or current[2] is None:
        st.info("Generate a verified draft from the Analyse step.")
        if st.button("Open analysis"):
            go("Analyse")
        return
    run, _, draft = current
    scores = score_run(store, run, draft)
    if scores.original is not None:
        proposed = f"{scores.coverage:.1f}%" if draft.approval else "Approve to calculate"
        st.write(f"**Resume coverage** · Original {scores.original:.1f}% · Proposed {proposed}")
        st.write(f"Same {scores.denominator} weighted points and job requirements as candidate fit.")
    else:
        st.caption("Resume coverage is not applicable for these requirements.")
    preview, evidence = st.columns([1, 1], gap="large")
    with preview:
        view = st.radio("Resume preview", ["Proposed", "Original"], horizontal=True)
        if view == "Original":
            st.text(profile.original or "No master resume was provided.")
        else:
            st.subheader(profile.name)
            if profile.contact:
                st.text(profile.contact)
            for url in profile.links:
                st.text(str(url))
            for label, lines in sections(draft):
                st.markdown(f"**{label}**")
                for line in lines:
                    st.text(f"• {line}")
            if not draft.claims:
                st.warning("The run found no lines that could be proposed. Add evidence in Profile and analyse again.")
    with evidence:
        st.subheader("Claim evidence")
        for number, claim in enumerate(draft.claims, 1):
            title = f"Line {number} · {claim.verdict.value.capitalize()}"
            if claim.attestation_required:
                title += " · Confirmed by candidate" if claim.candidate_confirmed else " · Confirmation needed"
            with st.expander(title, expanded=claim.verdict != Verdict.SUPPORTED):
                st.text(claim.text)
                st.text(claim.reason)
                evidence_box(store, run, [*claim.conflict_span_ids, *(key for item in claim.propositions
                                          for key in (*item.span_ids, *item.ownership_ids))])
                if claim.attestation_required and not claim.candidate_confirmed:
                    if st.button(f"Confirm line {number}", key=f"confirm-{claim.claim_id}"):
                        save_draft(store, run, attest(draft, claim.claim_id))
                with st.form(f"edit-{claim.claim_id}"):
                    text = st.text_input(f"Edit line {number}", value=claim.text, max_chars=500)
                    edit = st.form_submit_button(f"Recheck line {number}")
                    remove = st.form_submit_button(f"Remove line {number}")
                if edit or remove:
                    if edit and not text.strip():
                        st.error("Enter the revised line or remove it.")
                    else:
                        try:
                            changed = asyncio.run(revise(store, run, draft, claim.claim_id,
                                                         text.strip() if edit else None,
                                                         provider_for(settings, profile)))
                            save_draft(store, run, changed)
                        except (WorkflowError, ValueError) as exc:
                            st.error(str(exc))
    st.divider()
    ready = bool(draft.claims) and all(claim.verdict == Verdict.SUPPORTED and
                                     (not claim.attestation_required or claim.candidate_confirmed)
                                     for claim in draft.claims)
    if not draft.approval:
        if st.button("Approve verified draft", disabled=not ready, type="primary"):
            try:
                save_draft(store, run, approve(store, profile, run, draft), "approved")
            except WorkflowError as exc:
                st.error(str(exc))
        if not ready:
            st.caption("Resolve each unsupported line and confirm candidate statements to approve.")
        st.download_button("Download DOCX", data=b"", disabled=True)
        return
    try:
        validate_export(store, profile, run, draft)
    except WorkflowError as exc:
        st.error(str(exc))
        return
    st.success("Draft approved")
    if st.button("Prepare downloads", type="primary"):
        try:
            with st.spinner("Rendering and checking the approved documents…"):
                st.session_state["export"] = (draft.approval, export(store, profile, run, draft, settings))
        except WorkflowError as exc:
            st.error(str(exc))
    cached = st.session_state.get("export")
    if cached and cached[0] == draft.approval:
        artifacts = cached[1]
        prefix = f"proofcv-{run.run_id[:8]}"
        st.download_button("Download DOCX", artifacts.docx, f"{prefix}-resume.docx",
                           "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        if artifacts.pdf:
            st.download_button("Download PDF", artifacts.pdf, f"{prefix}-resume.pdf", "application/pdf")
        else:
            st.warning(f"DOCX available. {artifacts.warning}")
        with st.expander("Private evidence report"):
            st.caption("Contains private evidence and excerpts. Keep it separate from your application.")
            st.download_button("Download evidence JSON", artifacts.report_json, f"{prefix}-evidence_report.json",
                               "application/json")
            st.download_button("Download evidence Markdown", artifacts.report_md,
                               f"{prefix}-evidence_report.md", "text/markdown")
