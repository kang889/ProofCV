import pytest

from proofcv.config import Settings
from proofcv.workflow import budget
from proofcv.workflow.budget import MAX_INVESTIGATION, MAX_TOTAL


# Input: requirement counts | Action: match the graph's greedy group-of-4 grouping | Output: group count
@pytest.mark.parametrize("requirements, groups", [(1, 1), (4, 1), (5, 2), (15, 4), (17, 5), (20, 5), (24, 6)])
def test_group_count(requirements, groups):
    assert budget.group_count(requirements) == groups


# Input: group counts at default settings | Action: suggest a bounded plan | Output: proposed caps
@pytest.mark.parametrize("groups, investigation, total", [
    (1, 12, 24), (2, 12, 24), (3, 12, 24),   # small jobs keep the defaults
    (4, 16, 32), (5, 20, 36), (6, 24, 40),   # 15/17-20/24 criteria raise toward the ceiling
])
def test_plan_suggestion_scales_with_groups_within_caps(groups, investigation, total):
    plan = budget.plan(Settings(), groups)
    assert (plan.investigation, plan.total) == (investigation, total)
    assert plan.investigation <= MAX_INVESTIGATION and plan.total <= MAX_TOTAL


def test_plan_never_exceeds_hard_ceilings():
    plan = budget.plan(Settings(), 100)
    # Investigation caps at 24; total is investigation + 16 reserved downstream, so it caps at 40.
    assert plan.investigation == MAX_INVESTIGATION and plan.total == 40
    assert plan.total <= MAX_TOTAL


def test_plan_respects_explicit_small_test_limits():
    plan = budget.plan(Settings(investigation_calls=1, model_calls=1), 10)
    assert (plan.investigation, plan.total) == (1, 1)
    assert plan.raised is False


# Input: settings, saved budgets, groups | Action: enforce defaults unless approval recorded | Output: effective caps
def test_effective_enforces_defaults_without_recorded_approval():
    # A large job does NOT auto-raise the enforced budget; the suggestion needs explicit consent.
    caps = budget.effective(Settings(), {}, groups=5)
    assert (caps.investigation, caps.total) == (12, 24)


def test_effective_honours_recorded_approval_up_to_ceiling():
    caps = budget.effective(Settings(), {"approved_investigation_calls": 20, "approved_model_calls": 36}, groups=5)
    assert (caps.investigation, caps.total) == (20, 36)
    over = budget.effective(Settings(), {"approved_investigation_calls": 99, "approved_model_calls": 99}, groups=5)
    assert (over.investigation, over.total) == (MAX_INVESTIGATION, MAX_TOTAL)


def test_effective_never_lowers_below_recorded_approval_but_keeps_default_floor():
    # An approval below the configured default cannot shrink the floor.
    caps = budget.effective(Settings(), {"approved_investigation_calls": 2, "approved_model_calls": 2}, groups=1)
    assert (caps.investigation, caps.total) == (12, 24)


def test_plan_raised_flag_marks_above_default_plans():
    assert budget.plan(Settings(), 5).raised is True
    assert budget.plan(Settings(), 2).raised is False
