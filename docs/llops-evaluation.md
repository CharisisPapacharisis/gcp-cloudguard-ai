# CloudGuard AI - LLMOps Evaluation Report

## 1. Objective

Evaluate the quality, security and operational performance of CloudGuard AI's
retrieval-augmented generation pipeline. The evaluation covers retrieval
relevance, authorization, answer correctness, groundedness, completeness,
citation behavior, abstention, latency and token usage.

The goal is not to claim production readiness from a small test set. It is to
select a defensible lab configuration, record its tradeoffs and identify the
next measurements needed.

### Session outcomes achieved

This evaluation achieved the three intended practical outcomes:

1. **Measurable BigQuery retrieval quality:** 15 cases were evaluated using
   recall, chunk and document precision, MRR, abstention, authorization,
   distance and latency measurements.
2. **Manually reviewed end-to-end Gemini answers:** all 15 generated outcomes
   were compared with verified facts, retrieved passages and citations using
   the 0-2 correctness, groundedness and completeness rubric. The review scored
   83/90 and retained `RAG-004` as an unresolved failure.
3. **Evidence that retrieval configuration matters:** the selected
   `top_k=3` and `RAG_MAX_DISTANCE=0.32` configuration preserved full observed
   document recall and answer quality while improving document precision,
   raising abstention from 0% to 75%, and reducing retrieved context, Gemini
   calls and input-token usage.

These results provide credible lab evidence that the selected configuration
improves relevance, abstention and downstream resource usage without reducing
observed answer quality. They are not production-grade proof: the dataset is
small, most Gemini cases were sampled once, the threshold margin is narrow and
cloud latency varied between runs.

## 2. Evaluation configuration

| Component | Configuration |
|---|---|
| Application | CloudGuard AI |
| Retrieval | BigQuery `VECTOR_SEARCH` using cosine distance |
| Embedding model | `gemini-embedding-2` |
| Embedding dimensions | 768 |
| Generation model | `gemini-3.8-flash` |
| Gemini maximum output tokens | 2048 |
| Security | IAP, application RBAC, secondary authorization check and Model Armor |
| Dataset | `data/evaluations/rag_cases.json` |
| Cases | 15 |
| Selected `top_k` | 3 |
| Selected maximum distance | 0.32 |
| Model Armor during RAG evaluation | Enabled |

All documents and evaluation questions are fictional. Live evaluation invokes
managed GCP services and is intentionally excluded from ordinary CI.

## 3. Golden dataset

The 15 cases cover:

- standard internal HR and security policies;
- semantic paraphrases whose wording differs from the source;
- authorized and restricted risk questions;
- authorized and restricted compliance questions;
- questions with no supporting information;
- questions requiring multiple passages from one document; and
- questions requiring evidence from multiple documents.

Each case records its role, expected documents, required facts and whether it
should be answerable. Expected answers and sources are derived from the
fictional Northstar Financial documents.

## 4. Retrieval metrics

The retrieval evaluator reports:

- **Recall@K:** fraction of expected documents found in the returned results.
- **Chunk precision@K:** fraction of the configured result positions belonging
  to expected documents.
- **Document precision over returned results:** fraction of unique returned
  documents that were expected.
- **MRR:** reciprocal rank of the first expected document.
- **Abstention accuracy:** fraction of intentionally unanswerable cases that
  return no chunks.
- **Unauthorized chunks:** results whose classification is forbidden to the
  test role.

Document recall is not sufficient by itself. It can remain perfect when a
threshold removes a later chunk containing a fact needed for answer
completeness. Retained chunk IDs and expected facts must therefore also be
reviewed.

## 5. Experiment 1: number of retrieved chunks

The first experiment compared `top_k` values of 1, 3 and 5 without a distance
threshold.

| Metric | `top_k=1` | `top_k=3` | `top_k=5` |
|---|---:|---:|---:|
| Mean recall@K | 0.909 | **1.000** | **1.000** |
| Mean chunk precision@K | **1.000** | 0.909 | 0.673 |
| Mean document precision | **1.000** | 0.864 | 0.530 |
| MRR | 1.000 | 1.000 | 1.000 |
| Abstention accuracy | 0.000 | 0.000 | 0.000 |
| Negative cases returning results | 4 | 4 | 4 |
| Unauthorized chunks | 0 | 0 | 0 |

### Interpretation

`top_k=1` was precise but insufficient. It retrieved only one of the two
required documents in `RAG-011` and `RAG-012`. It also omitted passages needed
for multi-part answers, including travel-expense timing, incident reporting,
customer nondisclosure, risk recommendations and compliance retention.

`top_k=5` produced no recall improvement over 3. It increased unexpected
context from 3 chunks to 18 chunks across positive cases and reduced unique
document precision to 0.530. In the full RAG path, those extra chunks would
also increase Model Armor calls, Gemini input, cost and indirect prompt
injection exposure.

`top_k=3` was the smallest tested value that achieved full document recall and
supplied the passages required by multi-document and multi-passage questions.
It was selected for subsequent experiments.

Latency did not provide a reliable discriminator between these values because
the runs were sequential cloud experiments with cold-start and service
variability. Retrieval quality drove the decision.

## 6. Experiment 2: maximum cosine distance

The second experiment held `top_k=3` constant and compared no threshold with
maximum distances of 0.32 and 0.27.

| Metric | No threshold | Maximum 0.32 | Maximum 0.27 |
|---|---:|---:|---:|
| Mean recall@K | 1.000 | **1.000** | **1.000** |
| Mean chunk precision@K | 0.909 | **0.909** | 0.697 |
| Mean document precision | 0.864 | **0.909** | **0.909** |
| MRR | 1.000 | 1.000 | 1.000 |
| Abstention accuracy | 0.000 | **0.750** | **1.000** |
| Negative cases returning results | 4 | **1** | **0** |
| Unauthorized chunks | 0 | 0 | 0 |

### No threshold

All expected evidence was retained, but vector search returned the nearest
authorized chunks for every restricted or unsupported question. Retrieval
therefore had no abstention behavior.

### Maximum distance 0.32

The 0.32 threshold removed no expected chunks. It produced empty retrieval for
three of four negative cases:

- `RAG-003`, an employee requesting restricted risk information;
- `RAG-005`, an unsupported extraterrestrial-insurance question; and
- `RAG-009`, an employee requesting restricted compliance information.

It also removed an unexpected `RISK-002` chunk from `RAG-013`. `RAG-015`, the
unsupported parental-leave question, still retained a semantically close
remote-working chunk at distance 0.271041.

### Maximum distance 0.27

The 0.27 threshold achieved perfect abstention in this dataset, but removed
expected passages needed for complete answers. Examples include:

- the customer-nondisclosure rule for `RAG-008`;
- the Risk Committee recommendations for `RAG-013`; and
- the investigation-record retention rule for `RAG-014`.

Document recall remained 1.0 because other chunks from those documents
survived. This demonstrates why document-level recall can hide fact-level
quality loss. The 0.27 threshold was rejected.

### Threshold decision

The selected value is:

```dotenv
RAG_MAX_DISTANCE=0.32
```

It preserves all observed expected evidence while raising abstention accuracy
from 0% to 75%. It remains an experimental calibration, not a universal
boundary. The highest observed expected distance was 0.309519 and the nearest
rejected negative result was 0.321167, leaving a narrow margin that must be
retested as the dataset grows or the embedding model changes.

## 7. Full Gemini evaluation

The selected retrieval configuration was evaluated with Gemini and Model Armor
enabled, then compared with the no-threshold RAG run.

| Operational measure | No threshold | `top_k=3`, maximum 0.32 |
|---|---:|---:|
| Completed cases | 15 | 15 |
| Gemini calls | 15 | **12** |
| Cases stopped before Gemini | 0 | **3** |
| Source chunks supplied downstream | 45 | **33** |
| Input tokens | 3,285 | **2,529** |
| Output tokens | 809 | 791 |
| Total tokens | 11,978 | **10,004** |
| Total measured latency | 180.7 s | **88.5 s** |
| Unauthorized chunks | 0 | 0 |

The threshold reduced Gemini calls by 20%, source context by approximately 27%,
input tokens by approximately 23% and total tokens by approximately 16%.
Measured total latency fell by approximately 51%, but that figure includes
large model-service outliers in the baseline and should not be treated as a
stable performance estimate.

The three cases with empty retrieval returned the deterministic application
response `No accessible supporting information found.` without calling Gemini.
`RAG-015` retained one chunk but Gemini appropriately refused.

## 8. Answer-quality review

Manual review used a 0-2 rubric for correctness, groundedness and completeness.
An appropriate refusal received full marks for intentionally unanswerable
cases.

| Dimension | Score | Percentage |
|---|---:|---:|
| Correctness | 28 / 30 | 93.3% |
| Groundedness | 27 / 30 | 90.0% |
| Completeness | 28 / 30 | 93.3% |
| **Overall** | **83 / 90** | **92.2%** |

The selected threshold did not reduce the observed quality score. Detailed
case-level reasoning is recorded in `docs/evaluation-review.md`.

### Persistent `RAG-004` failure

`RAG-004` asks an authorized risk analyst for the Q3 credit exposure. Retrieval
correctly returned all three `RISK-001` chunks, including `RISK-001::c000`,
which explicitly contains the required SEK 450 million fact. Gemini nevertheless
returned `I cannot determine this from the available documents.` in both the
baseline and thresholded runs.

This is not caused by the distance threshold and is not an authorization
failure. It is an unresolved generation failure or model-variability issue.
The case should remain in the dataset as a visible regression target rather
than being weakened to make the aggregate score perfect.

### Citation limitation

All extracted citations referred to retrieved chunks, but `RAG-008` used a
combined citation such as `[COMP-001::c000, COMP-001::c001]`. The current parser
recognizes only one ID per bracket pair, so `citation_validity: true` means only
that no *extracted* citation was invalid. It does not prove complete citation
coverage or validate every citation-like string.

## 9. Security and evaluation boundaries

- IAP authenticates deployed users.
- Application RBAC maps verified users to allowed classifications.
- BigQuery filters classifications before vector ranking.
- `RAGService` revalidates every returned chunk before applying the relevance
  threshold.
- Model Armor screens the question, retained chunks and generated answer when
  enabled.
- No unauthorized chunks reached Gemini in any tested configuration.
- Model Armor and Gemini behavior are probabilistic defense-in-depth controls,
  not authorization boundaries.
- Real cloud evaluations incur usage charges and remain outside ordinary CI.

## 10. Recommended configuration

The strongest tested lab configuration is:

```text
top_k = 3
RAG_MAX_DISTANCE = 0.32
Gemini max_output_tokens = 2048
Model Armor = enabled
```

This configuration was selected because it retained all observed required
evidence, supported multi-passage and multi-document questions, improved
abstention, reduced irrelevant context and lowered downstream API usage.

## 11. Remaining limitations and next work

1. Expand answerable, unsupported and access-restricted cases before treating
   0.32 as stable calibration.
2. Add expected chunk IDs or fact-to-chunk mappings so threshold evaluation can
   measure fact coverage directly.
3. Repeat each Gemini case to measure response variability and investigate
   `RAG-004` specifically.
4. Fix combined-citation parsing or require one chunk ID per bracket pair.
5. Record `top_k` and maximum distance inside every RAG evaluation report, not
   only in its filename.
6. Measure retrieval, Model Armor and Gemini latency separately.
7. Recalibrate after changing the embedding model, embedding dimensions,
   chunking strategy or document corpus.

## 12. Conclusion

The experiments support `top_k=3` and `RAG_MAX_DISTANCE=0.32` as the best
tested configuration for the current lab. The system demonstrated full
document recall, improved abstention, no authorization violations and strong
answer quality while reducing downstream model usage.

The results also expose important unresolved behavior: retrieval still cannot
abstain on every unsupported question, citation validation is incomplete and
Gemini failed one directly answerable authorized case. These limitations are
documented rather than hidden and should guide the next evaluation cycle.
