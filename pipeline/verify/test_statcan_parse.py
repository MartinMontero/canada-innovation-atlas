"""Parser regression tests: exact 'Total -' matching (Phase 0 requirement)."""
from pipeline.sources.statcan_parse import find_total_rows, is_total_row


def test_accepts_exact_total_rows():
    assert is_total_row("Total - Age")
    assert is_total_row("  Total - Sex  ")


def test_rejects_naive_startswith_truncation_case():
    # The canadahex.ca bug: startswith("Total") truncated the table here.
    assert not is_total_row("Total visible minority population")


def test_rejects_other_total_like_labels():
    assert not is_total_row("Totals")
    assert not is_total_row("Total")
    assert not is_total_row("Subtotal - Age")
    assert not is_total_row("")
    assert not is_total_row(None)


def test_find_total_rows_does_not_truncate():
    labels = [
        "Total - Age",
        "15 to 24",
        "Total visible minority population",
        "25 to 54",
        "Total - Sex",
    ]
    assert find_total_rows(labels) == [(0, "Total - Age"), (4, "Total - Sex")]
