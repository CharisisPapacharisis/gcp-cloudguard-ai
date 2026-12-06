# CloudGuard AI costing guide

Use this guide to estimate what it costs to ingest documents, answer questions,
and operate the lab. The demand scenarios are illustrative workloads for the
fictional organization in the [project overview](../README.md).

## Identify each cost component

| Component | How usage is charged or measured |
|---|---|
| Gemini | Input and output tokens, with rates that depend on the model and applicable pricing tier. Retrieved context adds to input usage. [Model pricing](https://cloud.google.com/gemini-enterprise-agent-platform/generative-ai/pricing) |
| Gemini embeddings | Usage depends on the embedding model and input type. Text input for Gemini Embedding 2 is priced by input tokens. [Model pricing](https://cloud.google.com/gemini-enterprise-agent-platform/generative-ai/pricing) |
| BigQuery vector search | `VECTOR_SEARCH` uses BigQuery compute pricing. On-demand billing is based on bytes scanned. Capacity-based billing uses slots under the reservation. [Vector search pricing](https://docs.cloud.google.com/bigquery/docs/vector-search-intro#pricing) |
| BigQuery storage | Stored chunks, metadata, and vectors contribute to the table's storage usage. [BigQuery pricing](https://cloud.google.com/bigquery/pricing) |
| Model Armor | Token-based pricing for inspected content. Questions, retained chunks, and generated answers can all contribute when screening is enabled. [Model Armor overview](https://docs.cloud.google.com/model-armor/overview) |
| Cloud Run | vCPU and memory usage depend on the service's billing configuration. Request-based billing also meters requests. [Cloud Run pricing](https://cloud.google.com/run/pricing) |
| Cloud Storage | Source document storage, operations such as uploads and reads, and applicable data transfer. [Cloud Storage pricing](https://cloud.google.com/storage/pricing) |
| Artifact Registry | Storage for pushed container images and any applicable transfer charges. [Artifact Registry pricing](https://cloud.google.com/artifact-registry/pricing) |
| Logging and Monitoring | Chargeable usage, such as log volume or retention, depends on the feature and applicable allowances. [Observability pricing](https://cloud.google.com/products/observability/pricing) |
| Sensitive Data Protection | Inspection and de-identification usage from the separate experiment. [Sensitive Data Protection pricing](https://cloud.google.com/sensitive-data-protection/pricing) |

## Understand the difference between one-time and recurring costs

**One-time or occasional activities**

- Generate document embeddings during initial ingestion and regenerate them
  when rerunning ingestion after document, chunking, or embedding changes.
- Push and deploy new container images, provision resources, and run live
  evaluation experiments. Resources created during provisioning can incur
  ongoing charges.

**Per-user-question activities**

- Embed the question and run BigQuery vector search.
- With Model Armor enabled, inspect the question before retrieval, then
  inspect each retained chunk and any generated answer.
- Invoke Gemini when chunks survive the authorization and relevance checks.
  A question blocked at the first inspection skips retrieval and generation.
  Empty retrieval skips generation.

**Ongoing platform costs**

- Store source documents, BigQuery data, and retained container images.
- Account for chargeable logging and monitoring usage.
- Account for Cloud Run capacity kept active by the service's billing and
  scaling settings, plus any other billable project services.

These categories scale differently. Doubling question volume can roughly
double inference and inspection usage if average question and answer lengths,
retrieved context size, and the share of requests that reach each stage stay
similar. Document storage stays roughly constant if the corpus stays the same.

## Understand Model Armor's cost multiplier

With Model Armor enabled, a request that reaches generation and retains
three chunks makes up to five inspection calls:

1. Inspect the user's question before retrieval.
2. Inspect each of the three retained chunks in a separate call before generation.
3. Inspect Gemini's answer before returning it.

The number of calls depends on how far the request gets and how many chunks
survive filtering. A question blocked at the first inspection skips retrieval
and Gemini. If no chunks survive filtering, there is no chunk or answer
inspection.

Five calls can contribute different amounts of billable usage because the
question, chunks, and answer can have different token counts. Estimate costs
using the volume of inspected content and the applicable service terms.
[Model Armor pricing and token accounting](https://docs.cloud.google.com/model-armor/overview)

## Estimate Gemini inference cost

The `gemini_generation_completed` event records `input_tokens`,
`output_tokens`, and `total_tokens` when available. Use the input and output
counts separately because they can have different prices. The total is useful
for tracking overall usage.

### Understand the formula

For a standard text-generation tier with separate rates per million tokens:

```text
Estimated inference cost = (input_tokens × input price per million
                          + output_tokens × output price per million)
                          / 1,000,000
```

Use the rates for the model and tier that served the request. Longer prompts
and more retrieved context increase input usage. Depending on the model and
billing configuration, adjust for separately accounted reasoning tokens,
cached input, long-context tiers, or location. [Model pricing](https://cloud.google.com/gemini-enterprise-agent-platform/generative-ai/pricing)

This estimates Gemini generation alone. Embeddings, BigQuery, Model Armor,
and Cloud Run contribute separately to the full cost per question. Compare
estimates against Cloud Billing data to account for usage outside successful
generation events.

### Example calculation

Suppose a successful generation uses 2,000 input tokens and 300 billable
output tokens. Use illustrative rates of $0.50 per million input tokens and
$3.00 per million output tokens.

```text
Input cost  = 2,000 × $0.50 / 1,000,000 = $0.0010
Output cost =   300 × $3.00 / 1,000,000 = $0.0009
Total       =                            $0.0019
```

The illustrative cost is **$0.0019 per successful Gemini generation**,
excluding embeddings, BigQuery, Model Armor, and Cloud Run. The example rates
are hypothetical. Use the applicable pricing schedule for your selected
model when estimating actual costs.

## Define three demand scenarios

Northstar Financial is the fictional organization used in the lab. These scenarios are workload
assumptions for cost estimates rather than measured usage.

| Scenario | Active employees | Questions per employee per workday | Workdays per month | Monthly questions |
|---|---:|---:|---:|---:|
| Pilot | 50 | 3 | 20 | 3,000 |
| Department rollout | 500 | 5 | 20 | 50,000 |
| Enterprise rollout | 2,000 | 5 | 20 | 200,000 |

```text
Monthly questions = active employees × questions per employee per workday
                    × workdays per month
```

These totals represent submitted questions. To estimate Gemini generation
costs, account for the share of questions that reach generation.

## Present the estimate to a customer

| Figure | What to report |
|---|---|
| Cost per question | Divide estimated monthly workload cost by submitted questions. State which services are included and how many questions are expected to reach Gemini. |
| Cost per active user per month | Divide the same monthly cost by the number of active employees for the scenario. |
| Cost at projected peak usage | Show the estimated monthly cost for the high-demand scenario and state the assumed peak requests per minute or concurrent requests separately. Monthly volume alone cannot describe a traffic spike. |
| Costs that grow with token volume | Gemini generation, text embeddings, and Model Armor inspection. Estimate each using its own usage and pricing basis. |
| Relatively stable costs | Source documents, stored vectors, and retained container images may stay roughly constant as question volume grows, assuming the corpus and image retention stay stable. |

State the assumptions alongside the figures, including average prompt and
answer lengths, retrieved passages per question, the share of requests that
reach generation, the model and pricing tier, and traffic patterns. Use the
same scope for all figures so customers can compare scenarios.

Costs can scale unevenly. A longer prompt can cross a long-context pricing
threshold. Caching can change the price of reused input and may introduce
cache charges. Cloud Run concurrency changes how many requests share an
instance. Retrieving more passages can increase both Model Armor inspection
usage and Gemini input tokens. Recalculate the affected components when
these assumptions change.

## Evaluate practical optimizations

Judge savings alongside answer quality, security, and latency.

### Reduce unnecessary retrieved context

The existing retrieval-only comparison used no distance threshold. It
measured relevance and recall. Gemini input tokens were unmeasured in this sweep.

| Configuration | Mean document recall | Mean chunk precision | Gemini input tokens | Assessment |
|---|---:|---:|---|---|
| `top_k=1` | 0.909 | 1.000 | Unmeasured | Missed evidence for multi-document questions. |
| `top_k=3` | 1.000 | 0.909 | Unmeasured in this sweep | Smallest tested limit with full observed recall. |
| `top_k=5` | 1.000 | 0.673 | Unmeasured | Added irrelevant context without improving recall. |

In the separate end-to-end comparison at `top_k=3`, adding a maximum cosine
distance of `0.32` reduced Gemini calls from 15 to 12 and aggregate input
tokens from 3,285 to 2,529 across 15 cases. Retained chunks fell from 45 to
33, reducing the number of chunk inspections when Model Armor is enabled.
Observed document recall and manual answer quality held. Keep this as the
lab configuration. The latency comparison included large baseline outliers,
and one authorized question still received a false refusal. [Evaluation report](evaluation.md)

### Compare Gemini models on price and quality

The repository baseline is Gemini 3.8 Flash. Gemini 3.5 Flash-Lite is a
lower-priced candidate with an `eu` multi-region endpoint. Compare standard
non-global text rates in USD per million tokens as of November 25, 2026.

| Model | Uncached input | Text output including reasoning |
|---|---:|---:|
| Gemini 3.8 Flash, introductory rates through December 31, 2026 | $0.825 | $4.125 |
| Gemini 3.5 Flash-Lite | $0.33 | $2.75 |

Recheck rates before quoting savings. Confirm endpoint availability and
compatibility with the app's generation settings before running a comparison.
[Official pricing](https://cloud.google.com/model-garden/pricing) · [Flash-Lite model capabilities and locations](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-flash-lite)

Use the existing RAG evaluator with five representative golden cases covering
straightforward lookup, paraphrasing, multi-passage evidence, restricted access,
and unsupported questions. Hold retrieval and Model Armor settings constant.
Compare correctness, groundedness, completeness, citations, refusals, response
latency, input and output usage, and estimated cost per answer. Keep the
baseline until the candidate demonstrates acceptable quality and security.
The comparison above is based on published rates. Live candidate results are
pending.

### Consider caching

Application-level answer caching remains a design option. A repeated
remote-working question could reuse a prior answer, but a shared entry could
expose a Risk Analyst's answer to an employee. A future design would require:

- Cache isolation by role and effective authorization scope, with authorization
  checked on each read.
- Invalidation when source documents or permissions change.
- Controlled retention periods and explicit policy before caching confidential
  prompts or answers.
- A separate assessment of provider-side context caching, including model and
  endpoint support, retention, pricing, and data-handling requirements.

## Budget alerts and spend caps

Google Cloud offers alerts-only budgets that send notifications and spend
caps that can pause eligible services.
[Google Cloud spend cap budgets](https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps)

Terraform defines two optional monthly alerts-only budgets in
`infra/terraform/billing.tf`: SEK 100 for Cloud Run and SEK 300 for Gemini API.
Both notify at 50%, 80%, and 100% of the budget amount.
