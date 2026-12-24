import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from proofcv.schemas import Draft, Profile, Run, Source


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
                PRAGMA user_version=1;
            """)

    def profile(self) -> Profile | None:
        with self.connect(readonly=True) as db:
            row = db.execute("SELECT record FROM profile WHERE id=1").fetchone()
        return Profile.model_validate_json(row[0]) if row else None

    def save_profile(self, profile: Profile):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO profile VALUES (1, ?)", (profile.model_dump_json(),))

    def sources(self, ids: tuple[str, ...]) -> list[Source]:
        with self.connect(readonly=True) as db:
            rows = db.execute("SELECT record FROM sources WHERE id IN (SELECT value FROM json_each(?))",
                              (json.dumps(ids),)).fetchall()
        by_id = {source.source_id: source for row in rows if (source := Source.model_validate_json(row[0]))}
        return [by_id[key] for key in ids if key in by_id]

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
