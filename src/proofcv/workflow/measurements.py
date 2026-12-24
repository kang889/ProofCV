import re
from decimal import Decimal

from proofcv.evidence.index import tokens

DURATION = re.compile(r"\b(\d+(?:\.\d+)?)\s*(ms|milliseconds?|s|seconds?)\b", re.I)
WORKLOAD = re.compile(
    r"\b(\d[\d,]*)\s+((?:(?:local|synthetic|simulated|production|staging|concurrent)\s+){0,3})"
    r"(requests?|samples?|rows?|runs?|iterations?|items?)\b", re.I,
)
CONTEXT_WORDS = {"a", "the", "over", "same", "on", "at", "for", "in", "ms", "s", "was", "were"}


def conflicting_durations(first: str, second: str) -> bool:
    first_duration, second_duration = DURATION.findall(first), DURATION.findall(second)
    first_scope, second_scope = WORKLOAD.findall(first), WORKLOAD.findall(second)
    if not (len(first_duration) == len(second_duration) == len(first_scope) == len(second_scope) == 1):
        return False
    def scope(items):
        count, qualifiers, unit = items[0]
        return count.replace(",", ""), frozenset(qualifiers.lower().split()), unit.lower().rstrip("s")
    if scope(first_scope) != scope(second_scope):
        return False
    first_terms = set(tokens(first)) - CONTEXT_WORDS
    second_terms = set(tokens(second)) - CONTEXT_WORDS
    if len(first_terms & second_terms) < 3:
        return False
    # shortcut: overlapping workload and duration can flag distinct runs, add structured workload IDs when needed
    def millis(items):
        return Decimal(items[0][0]) * (1000 if items[0][1].lower() in {"s", "second", "seconds"} else 1)

    return millis(first_duration) != millis(second_duration)
