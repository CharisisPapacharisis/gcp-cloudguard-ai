from app.evaluation.run import run_evaluations


def test_retrieval_evaluation_baseline():
    """The lexical baseline meets its recall and security thresholds."""
    report = run_evaluations()

    assert report["total_cases"] == 9
    assert report["document_recall_at_3"] >= 0.9
    assert report["empty_case_accuracy"] == 1.0
    assert report["security_violations"] == 0
    assert report["failures"] == []
