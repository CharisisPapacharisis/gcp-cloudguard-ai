# What it costs to run the lab

[Project overview](../README.md) · [Evaluation results](evaluation.md) · [Operations](operations.md)

Start with how many questions people ask and how many reach Gemini. Then add
the cost of finding evidence, running the API, and keeping the documents
searchable.

## Worked estimate

**Example pilot: 50 people, three questions per workday, and 20 workdays per
month.** That gives 3,000 submitted questions. If 80% reach Gemini, the model
generates 2,400 answers that month.

Assume each generation uses 2,000 input tokens (the question, instructions,
and retrieved passages) and 300 billable output tokens, including reasoning.
At the January 2027 standard non-global Gemini 3.8 Flash rates used for this
example, input costs $1.65 per million tokens and output costs $8.25 per million.
[Google Cloud model pricing](https://cloud.google.com/model-garden/pricing)

```text
Cost per generation = (2,000 × $1.65 + 300 × $8.25) ÷ 1,000,000
                    = $0.005775
Pilot Gemini cost   = 2,400 × $0.005775 = $13.86 per month
```

| Example rollout | People | Questions per person per workday | Questions per month | Gemini per month |
|---|---:|---:|---:|---:|
| Pilot | 50 | 3 | 3,000 | $13.86 |
| Department | 500 | 5 | 50,000 | $231.00 |
| Enterprise | 2,000 | 5 | 200,000 | $924.00 |

All three scenarios use the same token assumptions, 20 workdays, and an 80%
generation rate. These are illustrative **Gemini-only estimates**. The pilot
works out to about $0.28 per active employee per month for generation.
For a project estimate, use the rates and usage for your deployment.
[Local estimation script](../scripts/estimate_ai_costs.py)

## What else goes into the bill?

| Cost | What drives it |
|---|---|
| Search | The embedding call converts the question to numbers for search. BigQuery then looks for matching passages. Measure billed data per search for on-demand BigQuery. [BigQuery pricing](https://cloud.google.com/bigquery/pricing) |
| Optional screening | Model Armor can inspect the question, each retained passage, and the answer. Longer or more numerous passages increase the amount screened. [Model Armor pricing](https://cloud.google.com/security/products/model-armor) |
| Hosting and logs | Cloud Run serves requests. Request volume, compute time, and traffic peaks affect sizing. Include billable logs and monitoring. [Cloud Run pricing](https://cloud.google.com/run/pricing) · [Observability pricing](https://cloud.google.com/products/observability/pricing) |
| Keeping documents searchable | Include stored originals, search data, and container images, plus the embedding and optional redaction calls needed to refresh the corpus. [Cloud Storage pricing](https://cloud.google.com/storage/pricing) · [Artifact Registry pricing](https://cloud.google.com/artifact-registry/pricing) · [Redaction pricing](https://cloud.google.com/sensitive-data-protection/pricing) |

Use request logs to see how much content went to Gemini. Use Cloud Billing
for the actual charges, including usage that the app logs do not fully capture.
[Request logs](operations.md#observe-a-request)

## Cost trade-offs

- **Send Gemini useful passages.** In the 15-case comparison, the relevance
  cutoff kept document recall steady and reduced Gemini input tokens by 23%.
  Three questions skipped generation entirely. Search and hosting still incur
  their own usage. [Evaluation results](evaluation.md#which-distance-cutoff-works)
- **Compare models on the same questions.** Gemini 3.5 Flash-Lite is a candidate
  with lower listed rates. Its answer quality and token usage were not measured
  in this lab. Compare the answers and billed usage before using it in a
  forecast. [Model pricing](https://cloud.google.com/model-garden/pricing) · [Answer review](evaluation.md#how-answers-were-reviewed)

## Budget alerts

The lab's optional monthly alerts are set at SEK 100 for Cloud Run and
SEK 300 for the Gemini platform. Alerts fire at 50%, 80%, and 100% of each
configured amount. The service keeps running when an alert fires.
[Budget configuration](../infra/terraform/billing.tf)
