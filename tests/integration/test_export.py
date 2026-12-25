from io import BytesIO

from docx import Document
from pypdf import PdfReader
import pytest

from proofcv.config import Settings
from proofcv.evidence.index import search
from proofcv.export.audit import export
from proofcv.export.pdf import executable
from proofcv.schemas import Claim, Draft, Profile, Proposition, Verdict
from proofcv.workflow.state import WorkflowError
from proofcv.workflow.verify import approve


def test_checked_export_and_private_report(tmp_path, store, sample):
    profile, run, _ = sample
    profile = Profile(**{**profile.model_dump(), "links": ("https://example.test/",)})
    store.save_profile(profile)
    _, span = search(store, run.run_id, "Python")[0]
    claim = Claim(claim_id="fixture", section="Projects", text=span.excerpt,
                  propositions=(Proposition(text=span.excerpt, span_ids=(span.span_id,)),),
                  verdict=Verdict.SUPPORTED, attestation_required=True, candidate_confirmed=True)
    draft = Draft(run_id=run.run_id, profile_version=profile.version, claims=(claim,))
    settings = Settings(data_dir=tmp_path)
    with pytest.raises(WorkflowError, match="Approve"):
        export(store, profile, run, draft, settings)
    draft = approve(store, profile, run, draft)
    result = export(store, profile, run, draft, settings)
    assert Document(BytesIO(result.docx)).paragraphs[0].text == profile.name
    assert span.span_id.encode() in result.report_json
    assert span.span_id.encode() in result.report_md
    assert span.span_id.encode() not in result.docx
    if executable(settings):
        assert result.pdf, result.warning
        assert len(PdfReader(BytesIO(result.pdf)).pages) == 1
    else:
        assert result.pdf is None and "unavailable" in result.warning
