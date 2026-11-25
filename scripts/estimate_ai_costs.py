"""Estimate illustrative Gemini inference costs without cloud calls."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Workload:
    """Describe monthly volume and estimated resource usage per question."""

    questions_per_month: int
    input_tokens_per_question: int
    output_tokens_per_question: int

    # Other per-question cost estimates in USD
    embedding_cost: float = 0.0
    bigquery_cost: float = 0.0
    armor_cost: float = 0.0
    cloud_run_cost: float = 0.0


@dataclass(frozen=True)
class ModelPricing:
    """Hold illustrative or published model rates in USD per million tokens."""

    model_name: str
    input_per_million: float
    output_per_million: float


def inference_cost(
    input_tokens: int,
    output_tokens: int,
    pricing: ModelPricing,
) -> float:
    """Estimate generation cost for the supplied input and output tokens."""
    if input_tokens < 0 or output_tokens < 0:
        raise ValueError("Token counts cannot be negative")

    return (
        input_tokens * pricing.input_per_million / 1_000_000
        + output_tokens * pricing.output_per_million / 1_000_000
    )


def estimate_monthly_cost(
    workload: Workload,
    pricing: ModelPricing,
) -> dict:
    """Estimate inference and optional per-question costs at monthly volume."""
    if workload.questions_per_month < 0:
        raise ValueError("Question count cannot be negative")

    per_question_inference = inference_cost(
        workload.input_tokens_per_question,
        workload.output_tokens_per_question,
        pricing,
    )

    per_question_other = (
        workload.embedding_cost
        + workload.bigquery_cost
        + workload.armor_cost
        + workload.cloud_run_cost
    )

    per_question_total = per_question_inference + per_question_other

    return {
        "model": pricing.model_name,
        "questions_per_month": workload.questions_per_month,
        "inference_per_question": per_question_inference,
        "other_per_question": per_question_other,
        "total_per_question": per_question_total,
        "monthly_inference": (per_question_inference * workload.questions_per_month),
        "monthly_total": (per_question_total * workload.questions_per_month),
    }


def main():
    """Print an illustrative inference cost comparison across question volumes."""
    # EXAMPLE rates only. Replace with actual
    # Google Cloud pricing for your selected model.
    pricing = ModelPricing(
        model_name="example-gemini-model",
        input_per_million=0.50,
        output_per_million=3.00,
    )

    for question_count in [
        100,
        1_000,
        10_000,
        100_000,
    ]:
        workload = Workload(
            questions_per_month=question_count,
            input_tokens_per_question=2_000,
            output_tokens_per_question=300,
        )

        result = estimate_monthly_cost(
            workload,
            pricing,
        )

        print(
            f"{question_count:>8,} questions | "
            f"${result['monthly_total']:>10,.2f} "
            "estimated inference-only cost"
        )


if __name__ == "__main__":
    main()
