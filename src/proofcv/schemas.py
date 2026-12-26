from datetime import datetime, timezone
from enum import StrEnum
from hashlib import sha256
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


def digest(text: str | bytes) -> str:
    return sha256(text.encode() if isinstance(text, str) else text).hexdigest()


def new_id() -> str:
    return uuid4().hex


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceType(StrEnum):
    RESUME = "resume"
    PORTFOLIO = "portfolio"
    CONFIRMATION = "user_confirmation"
    REPO = "repo"
    DOCUMENT = "document"
    JOB = "job"
    REFERENCE = "reference"


class Kind(StrEnum):
    PROJECT = "project"
    OWNERSHIP = "ownership"
    MEASUREMENT = "measurement"
    ASSERTION = "user_assertion"
    DEPENDENCY = "dependency"


class Source(Record):
    source_id: str = Field(default_factory=new_id)
    source_type: SourceType
    title: str
    locator: str = ""
    sha256: str
    version: str
    owner_selected: bool = True
    privacy: Literal["private", "public"] = "private"
    access_state: Literal["ok", "unavailable", "unsupported"] = "ok"
    notice: str = ""
    selection_key: str = ""
    snapshot_sha256: str = ""
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Span(Record):
    span_id: str
    source_id: str
    version: str
    excerpt: str = Field(min_length=1, max_length=1800)
    locator: str
    sha256: str
    evidence_kind: Kind
    link: HttpUrl | None = None
    file_id: str = ""
    start: int = 1
    end: int = 1


class Category(StrEnum):
    REQUIRED = "required"
    PREFERRED = "preferred"
    RESPONSIBILITY = "responsibility"
    LEARNING = "learning_outcome"
    ELIGIBILITY = "eligibility"


class AssessmentType(StrEnum):
    # R10: how a criterion is assessed, independent of required/preferred priority.
    QUALIFICATION = "qualification"      # demonstrable skill/knowledge/experience; scored
    BEHAVIORAL = "behavioral"            # past action / work style; qualitative
    PREFERENCE = "preference"            # motivation / interest / comfort; qualitative
    ELIGIBILITY = "eligibility"          # objective application condition
    CONTEXT = "context"                  # duty / learning outcome, not a stated requirement
    MIXED_UNSCORED = "mixed_unscored"    # inseparable mixed-type group or genuine ambiguity


class Criterion(Record):
    excerpt: str = Field(min_length=1, max_length=20_000)
    label: str = Field(min_length=1, max_length=180)
    category: Category
    operator: Literal["single", "AND", "OR"] = "single"
    alternatives: tuple[str, ...] = Field(default=(), max_length=8)
    minimum: str = ""
    priority: Literal["standard", "high", "ambiguous"] = "standard"
    # R10: nullable so legacy rows (score_policy "1") keep their meaning; new grade rows set it.
    assessment_type: AssessmentType | None = None
    classification_reason: str = Field(default="", max_length=400)


class Requirement(Criterion):
    requirement_id: str
    user_reviewed: bool = False
    score_responsibility: bool = False
    source_ranges: tuple[tuple[int, int], ...] = ()


class Status(StrEnum):
    DIRECT = "direct"
    TRANSFERABLE = "transferable"
    NOT_FOUND = "not_found"
    UNKNOWN = "unknown"


class Ownership(StrEnum):
    CONFIRMED = "confirmed"
    SELF_REPORTED = "self_reported"
    UNKNOWN = "unknown"
    CONFLICT = "conflict"


class Finding(Record):
    status: Status
    span_ids: tuple[str, ...] = Field(default=(), max_length=8)
    ownership: Ownership = Ownership.UNKNOWN
    rationale: str = Field(max_length=600)
    gap: str = Field(default="", max_length=400)
    eligibility: Literal["met", "not met", "unknown"] = "unknown"
    confidence: Literal["strong", "limited", "unknown"] = "unknown"


class Match(Finding):
    requirement_id: str
    alternatives: dict[str, Finding] = Field(default_factory=dict)


class Metric(Record):
    value: str
    unit: str
    scope: str
    timeframe: str = ""


class Proposition(Record):
    text: str = Field(min_length=1, max_length=500)
    span_ids: tuple[str, ...] = Field(min_length=1, max_length=8)
    ownership_ids: tuple[str, ...] = Field(default=(), max_length=4)
    metric: Metric | None = None


class ResumeLine(Record):
    section: Literal["Education", "Experience", "Projects", "Technical Skills"]
    entry: str = Field(default="", max_length=180, pattern=r"^[^\r\n]*$")
    text: str = Field(min_length=1, max_length=500, pattern=r"^[^\r\n]+$")
    propositions: tuple[Proposition, ...] = Field(min_length=1, max_length=6)
    requirement_ids: tuple[str, ...] = Field(default=(), max_length=10)


class Verdict(StrEnum):
    SUPPORTED = "supported"
    PARTIAL = "partial"
    REJECTED = "rejected"
    UNKNOWN = "unknown"
    CONFLICT = "conflict"


class Claim(ResumeLine):
    claim_id: str
    verdict: Verdict = Verdict.UNKNOWN
    reason: str = ""
    verified_requirements: tuple[str, ...] = ()
    conflict_span_ids: tuple[str, ...] = ()
    attestation_required: bool = False
    candidate_confirmed: bool = False
    verifier: Literal["", "live", "demo"] = ""


class CandidateSnapshot(Record):
    version: str = Field(default_factory=new_id)
    sources: tuple[str, ...] = ()
    original: str = ""


class Profile(CandidateSnapshot):
    name: str = Field(min_length=1, max_length=120, pattern=r"^[^\r\n]+$")
    contact: str = Field(default="", max_length=180, pattern=r"^[^\r\n]*$")
    links: tuple[HttpUrl, ...] = Field(default=(), max_length=4)
    github_account: str = Field(default="", pattern=r"^[A-Za-z0-9-]{0,39}$")
    resume_font: Literal["Calibri", "Times New Roman"] = "Calibri"


class IntakeItem(Record):
    item_id: str = Field(default_factory=new_id)
    role: Literal["master_resume", "job", "portfolio", "repo", "support", "reference", "declaration"]
    method: Literal["file", "text", "url"]
    title: str
    locator: str = ""
    status: Literal["pending", "ready", "needs_review", "unavailable", "unsupported"]
    source_id: str = ""
    version: str = ""
    sha256: str = ""
    preview: str = ""
    error_code: str = ""
    notice: str = ""
    ownership_account: str = ""


class IntakeDraft(Record):
    version: str = Field(default_factory=new_id)
    master: IntakeItem | None = None
    job: IntakeItem | None = None
    evidence: tuple[IntakeItem, ...] = ()
    failures: tuple[IntakeItem, ...] = ()
    job_input: str = ""
    resume_input: str = ""
    run_id: str = ""

    def candidate(self) -> CandidateSnapshot:
        ready = [item.source_id for item in self.evidence if item.source_id]
        return CandidateSnapshot(version=self.version,
                                 sources=tuple(dict.fromkeys([self.master.source_id, *ready])) if self.master else (),
                                 original=self.master.preview if self.master else "")


class Draft(Record):
    run_id: str
    profile_version: str
    claims: tuple[Claim, ...]
    approval: str = ""
    history: tuple[dict, ...] = ()


class Run(Record):
    run_id: str = Field(default_factory=new_id)
    profile_version: str
    job_version: str
    model: str
    prompt_version: str = "1"
    score_policy: str = "1"
    requirements: tuple[Requirement, ...] = ()
    matches: tuple[Match, ...] = ()
    trace: tuple[dict, ...] = ()
    budgets: dict = Field(default_factory=dict)
    usage: dict = Field(default_factory=dict)
    status: Literal["extracted", "partial", "investigated", "review", "approved", "exported"] = "extracted"
    mode: Literal["investigate", "grade"] = "investigate"
    warnings: tuple[str, ...] = ()
    extraction: dict = Field(default_factory=dict)
    pending_requirements: tuple[str, ...] = ()
    investigation_resumes: int = 0
