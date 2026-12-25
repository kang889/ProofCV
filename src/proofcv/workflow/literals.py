"""Classify digit-bearing tokens so technology versions and dates are not mistaken
for measured quantities (R8.3).

The verifier must still bind every literal to exact evidence: a version token like
``C++20`` must appear verbatim in the cited source (it cannot become ``C++23``), and a
measured number keeps the full value/unit/scope/timeframe check. This module only decides
which numbers participate in the *measured-quantity* consistency checks versus which are
identifier literals that are verified as whole tokens.
"""
import re

# A measured quantity: a standalone number or percentage, possibly with a unit suffix,
# that is NOT glued to letters (which would make it a version/identifier token).
NUMBER = re.compile(r"(?<![\w.+#])\d[\d,]*(?:\.\d+)?%?")

# Technology / version identifiers whose embedded digits are not measurements, e.g.
# C++20, C++23, Python3, OpenGL (fused forms), 3D, 2FA, SHA-256, COVID-19, and spaced
# dotted versions such as "Python 3.12" or "OpenGL 4.5". A bare "word number" pair (e.g.
# "over 1000", "at 17 ms") is NOT a version: the spaced form requires a dotted version
# number so arbitrary measured counts stay measurements.
VERSION_TOKEN = re.compile(
    r"(?<![\w.+#])(?:"
    r"[A-Za-z][\w.+#/-]*\d[\w.+#/-]*"        # name fused to a number: C++20, Python3, SHA-256
    r"|\d[\w.+#/-]*[A-Za-z][\w.+#/-]*"        # number fused to letters: 3D, 2FA, 4K
    r"|[A-Za-z][\w+#.-]*\s+v?\d+\.\d+(?:\.\d+)*"  # spaced dotted version: "Python 3.12", "OpenGL 4.5"
    r")",
)

# A standalone year or an explicit date, not a measurement.
YEAR = re.compile(r"(?<![\w.+#/-])(?:19|20)\d{2}(?![\w+#/-]|\.\d)")
DATE = re.compile(r"\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b|\b\d{4}[/-]\d{1,2}(?:[/-]\d{1,2})?\b")


def _digits(fragment: str) -> set[str]:
    return set(NUMBER.findall(fragment))


# Any bare digit run, used to pull the numbers out of an already-identified token.
_BARE = re.compile(r"\d[\d,]*(?:\.\d+)?%?")


# Input: text | Action: find digits that belong to version/date/identifier tokens |
# Output: the set of bare number strings to exclude from measured-quantity checks
def identifier_numbers(text: str) -> set[str]:
    found: set[str] = set()
    for match in (*VERSION_TOKEN.finditer(text), *DATE.finditer(text)):
        found |= set(_BARE.findall(match.group()))
    found |= set(YEAR.findall(text))
    return found


# Input: text | Action: split numbers into measured quantities vs identifier literals |
# Output: (measured-quantity numbers, identifier/version/date numbers) as string sets
def measured_numbers(text: str) -> set[str]:
    return _digits(text) - identifier_numbers(text)


# Input: text | Action: collect whole version/date tokens that must match evidence verbatim |
# Output: the set of lowercased identifier tokens
def identifier_tokens(text: str) -> set[str]:
    tokens = {match.group() for match in VERSION_TOKEN.finditer(text)}
    tokens |= {match.group() for match in DATE.finditer(text)}
    tokens |= set(YEAR.findall(text))
    return {token.strip().casefold() for token in tokens}
