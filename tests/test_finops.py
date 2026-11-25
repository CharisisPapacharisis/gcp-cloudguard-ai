import pytest

from scripts.estimate_ai_costs import (
    ModelPricing,
    Workload,
    estimate_monthly_cost,
    inference_cost,
)


def test_inference_cost():
    """Price input and output tokens at their respective rates."""
    pricing = ModelPricing(
        model_name="test",
        input_per_million=1.0,
        output_per_million=4.0,
    )

    cost = inference_cost(
        input_tokens=1_000,
        output_tokens=500,
        pricing=pricing,
    )

    assert cost == pytest.approx(0.003)


def test_monthly_cost():
    """Scale per-question costs by the monthly workload."""
    pricing = ModelPricing(
        model_name="test",
        input_per_million=1.0,
        output_per_million=4.0,
    )

    workload = Workload(
        questions_per_month=10_000,
        input_tokens_per_question=1_000,
        output_tokens_per_question=500,
    )

    result = estimate_monthly_cost(workload, pricing)

    assert result["monthly_total"] == pytest.approx(30.0)


def test_negative_tokens_rejected():
    """Reject negative token counts before estimating costs."""
    pricing = ModelPricing(
        model_name="test",
        input_per_million=1.0,
        output_per_million=4.0,
    )

    with pytest.raises(ValueError):
        inference_cost(-100, 500, pricing)
