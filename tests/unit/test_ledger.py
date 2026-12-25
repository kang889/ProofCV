"""R8.6: persistent cumulative paid-test allowance and PaidBudget hard cap."""
import pytest

from proofcv.workflow.ledger import Ledger, R8_CEILING
from proofcv.workflow.provider import PaidBudget, ProviderError


def test_ledger_persists_across_instances(tmp_path):
    path = tmp_path / "ledger.sqlite3"
    first = Ledger(path, "r8")
    assert first.reserved() == 0
    assert first.charge(5000, R8_CEILING) == 5000
    # A new instance (a new process) sees the accumulated reservation.
    second = Ledger(path, "r8")
    assert second.reserved() == 5000
    assert second.charge(3000, R8_CEILING) == 8000


def test_ledger_refuses_over_ceiling(tmp_path):
    ledger = Ledger(tmp_path / "ledger.sqlite3", "r8")
    assert ledger.charge(R8_CEILING - 10, R8_CEILING) == R8_CEILING - 10
    # A reservation that would exceed the ceiling is refused and the total is unchanged.
    assert ledger.charge(100, R8_CEILING) is None
    assert ledger.reserved() == R8_CEILING - 10


def test_ledger_reconciliation_releases_overestimate(tmp_path):
    ledger = Ledger(tmp_path / "ledger.sqlite3", "r8")
    ledger.charge(5000, R8_CEILING)
    # A negative delta (metered < reserved) releases the overestimate but never below zero.
    assert ledger.charge(-2000, R8_CEILING) == 3000
    assert ledger.charge(-10000, R8_CEILING) == 0


def test_paid_budget_charges_the_ledger(tmp_path):
    ledger = Ledger(tmp_path / "ledger.sqlite3", "r8")
    budget = PaidBudget(R8_CEILING, ledger=ledger, ceiling=R8_CEILING)
    amount = budget.claim(b"x" * 100, 200)
    assert amount == 100 + 4096 + 5 * 200
    assert ledger.reserved() == amount
    # Settling to a smaller metered value reconciles both the budget and the ledger.
    budget.settle(-50)
    assert ledger.reserved() == amount - 50


def test_paid_budget_hard_stops_at_cumulative_cap(tmp_path):
    ledger = Ledger(tmp_path / "ledger.sqlite3", "r8")
    ledger.charge(R8_CEILING - 100, R8_CEILING)  # prior spend from an earlier process
    budget = PaidBudget(R8_CEILING, ledger=ledger, ceiling=R8_CEILING)
    with pytest.raises(ProviderError, match="cumulative"):
        budget.claim(b"x" * 100, 200)  # would exceed the remaining 100 micro-USD
