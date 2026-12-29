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
    # R11: "improve" tags the separate evidence run; "grade" covers both the original and the regrade.
    mode: Literal["investigate", "grade", "improve"] = "investigate"
    warnings: tuple[str, ...] = ()
    extraction: dict = Field(default_factory=dict)
    pending_requirements: tuple[str, ...] = ()
    investigation_resumes: int = 0


# --- R11 improvement session records (P1) ---------------------------------------------------------
# Additive, persisted as validated JSON in the `improvement` table. Legacy runs never create one.

class GapState(StrEnum):
    UNCHECKED = "unchecked"          # not yet investigated in this revision
    SUPPORTED = "supported"          # evidence found; a change can be proposed
    RELATED = "related"              # only transferable/related evidence
    ASK = "ask"                      # ambiguous ownership; one question offered
    CONFIRMED = "confirmed"          # candidate answered; declaration recorded
    NONE_FOUND = "none_found"        # completed search, no evidence; practice task offered
    SKIPPED = "skipped"              # user skipped this gap in this revision
    BLOCKED = "blocked"              # unavailable / over budget / invalid


class GapDecision(Record):
    requirement_id: str
    state: GapState = GapState.UNCHECKED
    refs: tuple[str, ...] = Field(default=(), max_length=16)   # evidence span IDs observed
    reason: str = Field(default="", max_length=600)
    question: str = Field(default="", max_length=400)
    next_action: str = Field(default="", max_length=600)
    checked: bool = False                                      # a completed (not partial) search
    revision: int = 0


class ReviewChoice(StrEnum):
    PROPOSED = "proposed"
    SELECTED = "selected"
    DECLINED = "declined"
    EDITED = "edited"


class ProposedChange(Record):
    change_id: str = Field(default_factory=new_id)
    requirement_ids: tuple[str, ...] = Field(default=(), max_length=10)
    anchor: str = Field(default="", max_length=180)           # stable section+entry the edit targets
    operation: Literal["insert", "replace"] = "insert"
    original_text_hash: str = ""                              # for replace, hash of the line replaced
    claim: Claim
    choice: ReviewChoice = ReviewChoice.PROPOSED
    revision: int = 0


class ImprovementSession(Record):
    id: str = Field(default_factory=new_id)
    original_grade_id: str
    evidence_run_id: str = ""
    revised_grade_id: str = ""
    rubric_hash: str
    original_hash: str
    manifest_hash: str = ""                                   # selected evidence source manifest
    model: str
    prompt_version: str = "r11"
    revision: int = 0
    phase: Literal["grading", "investigating", "review", "verifying",
                   "ready_for_approval", "approved", "rendering", "comparing", "done"] = "investigating"
    status: Literal["active", "waiting_for_user", "partial", "blocked", "failed"] = "active"
    active_requirement_id: str = ""
    pending_reason: str = Field(default="", max_length=400)
    gaps: tuple[GapDecision, ...] = ()
    changes: tuple[ProposedChange, ...] = ()
    approval: str = ""                                        # digest of approved preview
    docx_sha256: str = ""
    comparison_state: Literal["", "pending", "ready", "failed"] = ""
    profile_json: str = ""                                    # pinned confirmed Profile for export/render


# --- D3/D4 skill-gap research records (isolated from grading and candidate evidence) --------------
# Additive. Research is future work, never candidate evidence: a ResearchPlan never writes to
# run_sources, Claim, grade matches or export lists, and never adds points.

class ResourceObservation(Record):
    resource_id: str
    kind: Literal["example", "project", "simulation", "documentation"]
    publisher: str = Field(default="", max_length=180)
    title: str = Field(default="", max_length=240)
    url: str = Field(default="", max_length=600)
    version: str = ""                                         # pinned commit/version if read
    content_hash: str = ""
    access: Literal["read", "metadata_only", "catalog_only", "unavailable"] = "catalog_only"
    summary: str = Field(default="", max_length=600)          # our own short paraphrase of observed facts
    origin: Literal["github_search", "catalog", "web"] = "catalog"
    notes: str = Field(default="", max_length=400)            # access/license caveats


class Recommendation(Record):
    recommendation_id: str = Field(default_factory=new_id)
    target_requirement_ids: tuple[str, ...] = Field(default=(), max_length=3)
    missing_components: tuple[str, ...] = Field(default=(), max_length=6)
    type: Literal["extend_existing_project", "new_practice_project",
                  "existing_external_activity", "study_resource"] = "new_practice_project"
    title: str = Field(min_length=1, max_length=200)
    why_relevant: str = Field(default="", max_length=600)
    difficulty: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    estimated_hours: str = Field(default="", max_length=60)   # estimate or provider-published, labelled
    time_label: Literal["estimate", "published", "unknown"] = "estimate"
    prerequisites: tuple[str, ...] = Field(default=(), max_length=5)
    tasks: tuple[str, ...] = Field(default=(), max_length=5)
    artifact: str = Field(default="", max_length=400)
    acceptance_checks: tuple[str, ...] = Field(default=(), min_length=0, max_length=6)
    source_refs: tuple[str, ...] = Field(default=(), max_length=6)   # ResourceObservation IDs
    limitation: str = Field(default="", max_length=400)
    candidate_project_ref: str = ""                           # local only; selected repo/project id
    status: Literal["not_started"] = "not_started"
    offline: bool = False                                     # True => labelled offline idea, not researched


class ResearchPlan(Record):
    id: str = Field(default_factory=new_id)
    original_grade_id: str
    comparison_grade_id: str = ""
    rubric_hash: str
    manifest_hash: str = ""
    gap_fingerprint: str = ""
    model: str
    prompt_version: str = "r11-skill-planner-v2"
    revision: int = 0
    consent_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    status: Literal["active", "no_targets", "no_results", "budget_exhausted",
                    "unavailable", "ready", "stale"] = "active"
    # D4: distinct plan-generation status (model) vs independent lookup status (external resources).
    plan_status: Literal["active", "ready_model", "model_error", "budget_exhausted",
                         "no_targets", "stale"] = "active"
    lookup_status: Literal["not_run", "found", "partial", "no_match", "unavailable",
                           "cap_reached"] = "not_run"
    observations: tuple[ResourceObservation, ...] = ()
    recommendations: tuple[Recommendation, ...] = ()
    terms: tuple[str, ...] = ()                               # sanitized generic search terms used
    notes: str = Field(default="", max_length=600)


# --- D3 strict model wire schemas (separate from persisted records; validated independently) ------
# The model NEVER supplies URLs, source metadata or factual citations in the draft; the server maps
# validated observation IDs to canonical links during enrichment.

class ResearchIntentWire(Record):
    target_id: str = Field(max_length=64, description="A target component ID from the planning context.")
    kind: Literal["example", "project", "simulation", "documentation", "any"] = "any"
    terms: tuple[str, ...] = Field(default=(), max_length=5,
                                   description="1-5 generic domain/technology nouns or short phrases. "
                                               "No identities, URLs, job phrases or private values.")


class PlanActivityWire(Record):
    target_ids: tuple[str, ...] = Field(min_length=1, max_length=3,
                                        description="Target component IDs this activity addresses.")
    type: Literal["extend_existing_project", "new_practice_project",
                  "existing_external_activity", "study_resource"]
    title: str = Field(min_length=6, max_length=160, description="A specific, original activity title.")
    why_relevant: str = Field(min_length=12, max_length=500,
                              description="Why this is the best next step for THIS candidate's gap and work.")
    difficulty: Literal["beginner", "intermediate", "advanced"]
    estimated_hours: str = Field(default="", max_length=40, description="An effort estimate range, or empty.")
    prerequisites: tuple[str, ...] = Field(default=(), max_length=5)
    tasks: tuple[str, ...] = Field(min_length=3, max_length=5,
                                   description="3-5 concrete, specific ordered steps with real inputs/outputs.")
    artifact: str = Field(min_length=6, max_length=300, description="The tangible deliverable produced.")
    acceptance_checks: tuple[str, ...] = Field(min_length=2, max_length=6,
                                               description="At least two measurable completion criteria.")
    limitation: str = Field(min_length=6, max_length=400,
                            description="What this does NOT establish (experience/credentials/compliance).")
    candidate_project_ref: str = Field(default="", max_length=64,
                                       description="An opaque project ref from context, only if truly applicable.")


class PlanDraftWire(Record):
    activities: tuple[PlanActivityWire, ...] = Field(min_length=1, max_length=3)
    research_intents: tuple[ResearchIntentWire, ...] = Field(default=(), max_length=2)
