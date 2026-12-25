"""Persistent cumulative paid-test allowance (R8.6).

The in-memory ``PaidBudget`` reset every CLI process, so three separate ``minimal`` checks
could each reserve against a fresh US$0.25 and hide the true cumulative spend. This ledger
stores one atomic cumulative counter in ignored local state, keyed by a stable campaign ID,
so every process, retry and stage charges against the same hard ceiling.

Amounts are integer millionths of a US dollar (micro-USD), matching ``PaidBudget``.
"""
import sqlite3
from pathlib import Path

# Owner-approved R8 synthetic-live ceiling: US$0.25 == 250000 micro-USD. Never raised here.
R8_CEILING = 250_000


class Ledger:
    # Input: ignored data dir + campaign id | Action: open an atomic cumulative counter |
    # Output: a Ledger that persists reserved micro-USD across processes
    def __init__(self, path: Path, campaign: str):
        self.path = Path(path)
        self.campaign = campaign
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS allowance (campaign TEXT PRIMARY KEY, reserved INTEGER NOT NULL)")

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.execute("PRAGMA journal_mode=WAL")
        return db

    # Input: none | Action: read the cumulative reserved micro-USD | Output: int (0 if unset)
    def reserved(self) -> int:
        with self._connect() as db:
            row = db.execute("SELECT reserved FROM allowance WHERE campaign=?", (self.campaign,)).fetchone()
        return row[0] if row else 0

    # Input: a signed delta in micro-USD, the hard ceiling | Action: atomically add the delta if it
    #        keeps the cumulative total within the ceiling | Output: the new cumulative total, or None
    #        when the reservation would exceed the ceiling (caller must refuse the request)
    def charge(self, delta: int, ceiling: int) -> int | None:
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT reserved FROM allowance WHERE campaign=?", (self.campaign,)).fetchone()
            current = row[0] if row else 0
            total = current + delta
            if delta > 0 and total > ceiling:
                db.execute("ROLLBACK")
                return None
            total = max(total, 0)
            db.execute("INSERT INTO allowance VALUES (?, ?) ON CONFLICT(campaign) DO UPDATE SET reserved=?",
                       (self.campaign, total, total))
        return total
