import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from proofcv.schemas import Draft, ImprovementSession, IntakeDraft, Profile, Run, Source


class Storage:
    def __init__(self, path: Path):
        self.path = path.resolve()

    @contextmanager
    def connect(self, *, readonly: bool = False):
        target = f"{self.path.as_uri()}?mode=ro" if readonly else self.path
        db = sqlite3.connect(target, uri=readonly, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
        finally:
            db.close()

    def initialize(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS sources (
                    id TEXT PRIMARY KEY, record TEXT NOT NULL, raw BLOB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS spans (
                    id TEXT PRIMARY KEY, source_id TEXT NOT NULL REFERENCES sources(id),
                    record TEXT NOT NULL
                );
                CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(
                    span_id UNINDEXED, body, tokenize='unicode61'
                );
                CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY CHECK(id=1), record TEXT);
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY, record TEXT NOT NULL, draft TEXT, job TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS run_sources (
                    run_id TEXT REFERENCES runs(id), source_id TEXT REFERENCES sources(id),
                    PRIMARY KEY (run_id, source_id)
                );
                CREATE TABLE IF NOT EXISTS intake (id INTEGER PRIMARY KEY CHECK(id=1), record TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS web_snapshots (
                    source_id TEXT PRIMARY KEY REFERENCES sources(id), raw BLOB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS model_attempts (
                    run_id TEXT NOT NULL REFERENCES runs(id), stage TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS model_attempts_run ON model_attempts(run_id, stage);
                CREATE TABLE IF NOT EXISTS tool_attempts (
                    run_id TEXT NOT NULL REFERENCES runs(id), targets TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS tool_attempts_run ON tool_attempts(run_id);
                CREATE TABLE IF NOT EXISTS improvement (
                    id TEXT PRIMARY KEY,
                    original_grade_id TEXT NOT NULL REFERENCES runs(id),
                    revision INTEGER NOT NULL,
                    record TEXT NOT NULL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS improvement_original
                    ON improvement(original_grade_id);
                CREATE TABLE IF NOT EXISTS research (
                    id TEXT PRIMARY KEY,
                    original_grade_id TEXT NOT NULL REFERENCES runs(id),
                    revision INTEGER NOT NULL,
                    record TEXT NOT NULL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS research_original
                    ON research(original_grade_id);
                PRAGMA user_version=6;
            """)

    def profile(self) -> Profile | None:
        with self.connect(readonly=True) as db:
            row = db.execute("SELECT record FROM profile WHERE id=1").fetchone()
        return Profile.model_validate_json(row[0]) if row else None

    def save_profile(self, profile: Profile):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO profile VALUES (1, ?)", (profile.model_dump_json(),))

    def intake(self) -> IntakeDraft | None:
        with self.connect(readonly=True) as db:
            row = db.execute("SELECT record FROM intake WHERE id=1").fetchone()
        return IntakeDraft.model_validate_json(row[0]) if row else None

    def save_intake(self, draft: IntakeDraft):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT record FROM intake WHERE id=1").fetchone()
            db.execute("INSERT OR REPLACE INTO intake VALUES (1, ?)", (draft.model_dump_json(),))
            if row:
                old = IntakeDraft.model_validate_json(row[0])
                for source_id in self.intake_sources(old) - self.intake_sources(draft):
                    self.delete_unused_source(db, source_id)

    @staticmethod
    def intake_sources(draft):
        return {item.source_id for item in (draft.master, draft.job, *draft.evidence, *draft.failures)
                if item and item.source_id}

    def discard_unused_source(self, source_id: str):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT record FROM intake WHERE id=1").fetchone()
            if not row or source_id not in self.intake_sources(IntakeDraft.model_validate_json(row[0])):
                self.delete_unused_source(db, source_id)

    @staticmethod
    def delete_unused_source(db, source_id):
        if db.execute("SELECT 1 FROM run_sources WHERE source_id=? LIMIT 1", (source_id,)).fetchone():
            return
        confirmed = db.execute("SELECT record FROM profile WHERE id=1").fetchone()
        if confirmed and source_id in Profile.model_validate_json(confirmed[0]).sources:
            return
        db.execute("DELETE FROM search WHERE span_id IN (SELECT id FROM spans WHERE source_id=?)", (source_id,))
        for table in ("spans", "web_snapshots"):
            db.execute(f"DELETE FROM {table} WHERE source_id=?", (source_id,))
        db.execute("DELETE FROM sources WHERE id=?", (source_id,))

    def candidate(self):
        draft, profile = self.intake(), self.profile()
        if draft is None or (profile and draft.version == profile.version):
            return profile
        return draft.candidate()

    def claim_model_attempt(self, run_id: str, stage: str, total_limit: int, stage_limit: int) -> bool:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            counts = dict(db.execute("SELECT stage, count(*) FROM model_attempts WHERE run_id=? GROUP BY stage",
                                     (run_id,)).fetchall())
            if sum(counts.values()) >= total_limit or counts.get(stage, 0) >= stage_limit:
                return False
            db.execute("INSERT INTO model_attempts VALUES (?, ?)", (run_id, stage))
        return True

    def model_attempts(self, run_id: str) -> dict[str, int]:
        with self.connect(readonly=True) as db:
            return dict(db.execute("SELECT stage, count(*) FROM model_attempts WHERE run_id=? GROUP BY stage",
                                   (run_id,)).fetchall())

    def claim_tool_attempt(self, run_id: str, targets: tuple[str, ...], total_limit: int, per_target: int) -> bool:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            total = db.execute("SELECT count(*) FROM tool_attempts WHERE run_id=?", (run_id,)).fetchone()[0]
            counts = db.execute("""SELECT value, count(*) FROM tool_attempts, json_each(targets)
                                   WHERE run_id=? GROUP BY value""", (run_id,)).fetchall()
            used = dict(counts)
            if total >= total_limit or any(used.get(key, 0) >= per_target for key in targets):
                return False
            db.execute("INSERT INTO tool_attempts VALUES (?, ?)", (run_id, json.dumps(targets)))
        return True

    def sources(self, ids: tuple[str, ...]) -> list[Source]:
        with self.connect(readonly=True) as db:
            rows = db.execute("SELECT record FROM sources WHERE id IN (SELECT value FROM json_each(?))",
                              (json.dumps(ids),)).fetchall()
        by_id = {source.source_id: source for row in rows if (source := Source.model_validate_json(row[0]))}
        return [by_id[key] for key in ids if key in by_id]

    def raw_source(self, source_id: str) -> bytes | None:
        with self.connect(readonly=True) as db:
            row = db.execute("SELECT raw FROM sources WHERE id=?", (source_id,)).fetchone()
        return row[0] if row else None

    def save_run(self, run: Run, *, job: str | None = None, sources: tuple[str, ...] = (),
                 draft: Draft | None = None):
        with self.connect() as db:
            if job is not None:
                db.execute("INSERT INTO runs VALUES (?, ?, NULL, ?)",
                           (run.run_id, run.model_dump_json(), job))
                db.executemany("INSERT INTO run_sources VALUES (?, ?)",
                               ((run.run_id, source) for source in sources))
            else:
                db.execute("UPDATE runs SET record=?, draft=? WHERE id=?", (
                    run.model_dump_json(), draft.model_dump_json() if draft else None, run.run_id,
                ))

    def load_run(self, run_id: str | None = None) -> tuple[Run, str, Draft | None] | None:
        with self.connect(readonly=True) as db:
            row = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone() if run_id else (
                db.execute("SELECT * FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
            )
        if row is None:
            return None
        draft = Draft.model_validate_json(row["draft"]) if row["draft"] else None
        return Run.model_validate_json(row["record"]), row["job"], draft

    # --- R11 improvement session persistence (P1) -------------------------------------------------

    def improvement_for(self, original_grade_id: str) -> ImprovementSession | None:
        # Input: an original grade run id | Action: load the one session bound to it | Output: session or None.
        with self.connect(readonly=True) as db:
            row = db.execute("SELECT record FROM improvement WHERE original_grade_id=?",
                             (original_grade_id,)).fetchone()
        return ImprovementSession.model_validate_json(row[0]) if row else None

    def create_improvement(self, session: ImprovementSession) -> ImprovementSession:
        # Input: a new session | Action: insert exactly one per original grade (unique) | Output: it.
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO improvement VALUES (?, ?, ?, ?)",
                       (session.id, session.original_grade_id, session.revision, session.model_dump_json()))
        return session

    def save_improvement(self, session: ImprovementSession, *, expected_revision: int) -> ImprovementSession:
        # Input: a session + the revision the caller read | Action: optimistic-locked update that
        # rejects stale concurrent writes (another tab) | Output: the saved session.
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT revision FROM improvement WHERE id=?", (session.id,)).fetchone()
            if row is None:
                raise ValueError("The improvement session no longer exists.")
            if row[0] != expected_revision:
                raise ValueError("This improvement session changed in another session. Reload it.")
            db.execute("UPDATE improvement SET revision=?, record=? WHERE id=?",
                       (session.revision, session.model_dump_json(), session.id))
        return session

    def run_source_ids(self, run_id: str) -> set[str]:
        # Input: a run id | Action: read the exact sources authorised for it | Output: id set.
        with self.connect(readonly=True) as db:
            rows = db.execute("SELECT source_id FROM run_sources WHERE run_id=?", (run_id,)).fetchall()
        return {row[0] for row in rows}

    # --- D3/D4 research plan persistence (isolated from grade/evidence) ---------------------------

    def research_for(self, original_grade_id: str):
        # Input: an original grade id | Action: load the one research plan bound to it | Output: plan or None.
        from proofcv.schemas import ResearchPlan
        with self.connect(readonly=True) as db:
            row = db.execute("SELECT record FROM research WHERE original_grade_id=?",
                             (original_grade_id,)).fetchone()
        return ResearchPlan.model_validate_json(row[0]) if row else None

    def save_research(self, plan):
        # Input: a research plan | Action: upsert exactly one per original grade | Output: the plan.
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR REPLACE INTO research VALUES (?, ?, ?, ?)",
                       (plan.id, plan.original_grade_id, plan.revision, plan.model_dump_json()))
        return plan
