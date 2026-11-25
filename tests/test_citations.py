from app.evaluation.citations import citations_valid


def test_valid_citation():
    """Accept a citation that references a retrieved source."""
    assert citations_valid(
        "Three days [HR-001::c000].",
        {"HR-001::c000"},
    )


def test_invalid_citation():
    """Reject a citation that references an unknown source."""
    assert not citations_valid(
        "Three days [FAKE-001::c000].",
        {"HR-001::c000"},
    )


def test_missing_citation():
    """Reject an answer that contains no source citation."""
    assert not citations_valid(
        "Employees may work remotely three days.",
        {"HR-001::c000"},
    )
