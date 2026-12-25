"""R8.4: a complete multi-entry resume is not truncated per section and keeps every entry."""
from io import BytesIO

from docx import Document

from proofcv.config import Settings
from proofcv.evidence.index import search
from proofcv.export.checks import expected, verify_docx
from proofcv.export.docx import render, sections
from proofcv.ingest.profile import add_document
from proofcv.schemas import Claim, Draft, Profile, Proposition, Run, SourceType, Verdict, digest
from proofcv.workflow.drafting import Proposal


def _claim(text, span_id, section, entry):
    return Claim(claim_id=digest(text)[:12], section=section, entry=entry, text=text,
                 propositions=(Proposition(text=text, span_ids=(span_id,)),),
                 verdict=Verdict.SUPPORTED)


def test_multi_entry_resume_keeps_every_entry(store):
    master = "\n".join([
        "Acme intern: built a Python service.",
        "Acme intern: wrote unit tests for the service.",
        "Beta co-op: maintained a data pipeline.",
        "Beta co-op: documented the pipeline for the team.",
    ])
    source, _ = add_document(store, "resume.txt", master.encode(), SourceType.RESUME)
    profile = Profile(name="Alex Sample", contact="alex@example.test",
                      sources=(source.source_id,), original=master)
    store.save_profile(profile)
    run = Run(profile_version=profile.version, job_version=digest(master), model="synthetic-demo/v1")
    store.save_run(run, job="Fixture", sources=(source.source_id,))

    def span_for(term):
        return next(span for _, span in search(store, run.run_id, term) if term.split()[0] in span.excerpt)

    claims = (
        _claim(span_for("Acme Python").excerpt, span_for("Acme Python").span_id, "Experience", "Acme — Intern"),
        _claim(span_for("Acme tests").excerpt, span_for("Acme tests").span_id, "Experience", "Acme — Intern"),
        _claim(span_for("Beta pipeline").excerpt, span_for("Beta pipeline").span_id, "Experience", "Beta — Co-op"),
        _claim(span_for("Beta documented").excerpt, span_for("Beta documented").span_id, "Experience", "Beta — Co-op"),
    )
    draft = Draft(run_id=run.run_id, profile_version=profile.version, claims=claims)

    # Two distinct entries survive, each with its bullets — not collapsed to 3 lines for the section.
    grouped = list(sections(draft))
    assert len(grouped) == 1 and grouped[0][0] == "Experience"
    entry_labels = [entry for entry, _ in grouped[0][1]]
    assert entry_labels == ["Acme — Intern", "Beta — Co-op"]

    data = render(profile, draft)
    verify_docx(data, profile, draft)  # raises if structure/order differs
    texts = [p.text.removeprefix("•  ") for p in Document(BytesIO(data)).paragraphs]
    assert "Acme — Intern" in texts and "Beta — Co-op" in texts
    assert texts == expected(profile, draft)


def test_proposal_accepts_more_than_twelve_lines():
    # The schema cap no longer blocks a realistic multi-entry resume.
    assert Proposal.model_fields["lines"].metadata  # has a max_length constraint
    lines = tuple(
        Claim(claim_id=f"c{i}", section="Experience", entry=f"Role {i // 3}",
              text=f"Did task number {i}.",
              propositions=(Proposition(text=f"Did task number {i}.", span_ids=("x",)),))
        for i in range(20)
    )
    Proposal(lines=lines)  # 20 > old max of 12; must validate
