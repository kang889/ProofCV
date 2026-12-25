import json
from dataclasses import asdict, dataclass

from proofcv.evidence.index import authorized_sources, read_span
from proofcv.export.checks import verify_docx, verify_pdf
from proofcv.export.docx import render
from proofcv.export.pdf import PDFUnavailable, convert
from proofcv.schemas import digest
from proofcv.workflow.scoring import score_run
from proofcv.workflow.state import WorkflowError
from proofcv.workflow.verify import validate_export


@dataclass(frozen=True)
class Artifacts:
    docx: bytes
    pdf: bytes | None
    report_json: bytes
    report_md: bytes
    warning: str


def export(store, profile, run, draft, settings) -> Artifacts:
    validate_export(store, profile, run, draft)
    docx = render(profile, draft)
    verify_docx(docx, profile, draft)
    pdf = None
    warning = ""
    for compact in (False, True):
        try:
            candidate_docx = render(profile, draft, compact=True) if compact else docx
            candidate = convert(candidate_docx, settings)
            verify_pdf(candidate, profile, draft)
            verify_docx(candidate_docx, profile, draft)
            docx, pdf = candidate_docx, candidate
            break
        except PDFUnavailable as exc:
            warning = str(exc)
            break
        except WorkflowError as exc:
            if compact:
                raise WorkflowError(f"{exc} Export is paused until the layout passes.") from exc
    validate_export(store, profile, run, draft)
    ids = {key for match in run.matches for member in (match, *match.alternatives.values())
           for key in member.span_ids}
    ids.update(key for claim in draft.claims for item in claim.propositions
               for key in (*item.span_ids, *item.ownership_ids))
    ids.update(key for claim in draft.claims for key in claim.conflict_span_ids)
    spans = [item[1].model_dump(mode="json") for key in sorted(ids)
             if (item := read_span(store, run.run_id, key))]
    report = {
        "run": run.model_dump(mode="json"), "draft": draft.model_dump(mode="json"),
        "sources": [source.model_dump(mode="json") for source in authorized_sources(store, run.run_id)],
        "spans": spans, "scores": asdict(score_run(store, run, draft)),
        "model_attempts": store.model_attempts(run.run_id),
        "export": {"docx_sha256": digest(docx), "pdf_sha256": digest(pdf) if pdf else None,
                   "warning": warning},
    }
    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    markdown = "# Private ProofCV evidence report\n\n" + "\n".join(
        "    " + line for line in serialized.splitlines()
    ) + "\n"
    return Artifacts(docx, pdf, serialized.encode(), markdown.encode(), warning)
