"""Strict parsing helpers for Statistics Canada CSV tables.

Rule: a total row is one whose label begins with the exact token "Total -".
A naive startswith("Total") truncates tables at labels such as
"Total visible minority population" (see Phase 0 regression tests).
"""

TOTAL_PREFIX = "Total -"


def is_total_row(label: str) -> bool:
    """True only for labels that are a StatCan total row, e.g. 'Total - Age'."""
    if not isinstance(label, str):
        return False
    return label.strip().startswith(TOTAL_PREFIX)


def find_total_rows(labels):
    """Return (index, label) pairs for every exact total row."""
    return [(i, lab) for i, lab in enumerate(labels) if is_total_row(lab)]
