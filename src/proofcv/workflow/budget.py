"""Deterministic investigation budget planning (R7.1).

One authoritative, side-effect-free helper that the scheduler, provider, UI and
tests all read, so the effective caps never diverge between defaults, saved
approvals and what the database actually counts. No model calls here.
"""
from dataclasses import dataclass

from proofcv.config import Settings

# Hard ceilings from Settings bounds; the plan never proposes above these.
MAX_INVESTIGATION = 24
MAX_TOTAL = 48
# Downstream slots reserved for one generation, verification batches, repairs and
# edit/verification checks once investigation has a 4-per-group allowance.
DOWNSTREAM_RESERVE = 16
# Production investigation group size (graph.investigate default); greedy grouping
# fills every group but the last, so the group count is ceil(n / GROUP_SIZE).
GROUP_SIZE = 4


# Input: a requirement count | Action: match graph grouping | Output: number of groups
def group_count(requirements: int) -> int:
    return -(-max(requirements, 0) // GROUP_SIZE)


@dataclass(frozen=True)
class Plan:
    groups: int
    investigation: int
    total: int

    @property
    def raised(self) -> bool:
        # True when the plan exceeds the configured defaults and needs explicit consent.
        return self.investigation > 12 or self.total > 24


# Input: settings, actual group count | Action: derive bounded effective caps | Output: Plan
def plan(settings: Settings, groups: int) -> Plan:
    groups = max(groups, 0)
    base_investigation = settings.investigation_calls
    base_total = settings.model_calls
    # Explicit smaller test/config limits are never silently boosted.
    if base_investigation < 12 or base_total < 24:
        return Plan(groups, base_investigation, base_total)
    if groups < 4:
        return Plan(groups, base_investigation, base_total)
    investigation = min(MAX_INVESTIGATION, max(base_investigation, 4 * groups))
    total = min(MAX_TOTAL, max(base_total, investigation + DOWNSTREAM_RESERVE))
    return Plan(groups, investigation, total)


# Input: saved Run.budgets, settings, group count | Action: enforce the configured defaults, widened
#         only by an explicit per-run recorded approval (approved_* keys), never by the auto-raise
#         suggestion from plan() | Output: Plan
def effective(settings: Settings, budgets: dict, groups: int) -> Plan:
    approved_investigation = budgets.get("approved_investigation_calls")
    approved_total = budgets.get("approved_model_calls")
    investigation = settings.investigation_calls
    total = settings.model_calls
    if isinstance(approved_investigation, int):
        investigation = min(MAX_INVESTIGATION, max(investigation, approved_investigation))
    if isinstance(approved_total, int):
        total = min(MAX_TOTAL, max(total, approved_total))
    return Plan(groups, investigation, total)
