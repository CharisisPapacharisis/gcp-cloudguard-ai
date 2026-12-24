# Evaluation and findings

[Project overview](../README.md) · [Security controls](security.md) · [Cost impact](costing.md#cost-trade-offs)

On 15 synthetic cases, the lab retained all expected documents observed in
the positive cases with up to three passages and a cosine-distance cutoff of
`0.32`. The cutoff reduced Gemini input tokens by 23% compared with the
unfiltered run. One of four negative cases still returned context, and one
answerable question still received a false refusal. These are calibration
results on a small synthetic dataset.

[Retrieval results](#retrieval-results) · [Answer review](#how-answers-were-reviewed) · [Security experiments](#security-experiments) · [Reproduce the checks](#reproduce-the-checks)

## What was tested

The [cloud case file](../data/evaluations/rag_cases.json) contains 11 answerable
cases and 4 negative cases. Two negatives ask for restricted
evidence as an employee and two ask about topics absent from the corpus. Where
a question is answerable, the file names the expected documents and facts. For
example, the same credit-risk question is evaluated as an employee in
`RAG-003` and as a risk analyst in `RAG-004`.

The cloud retrieval script checks what BigQuery returns for a supplied role.
The end-to-end RAG script supplies the role directly to the service, runs
retrieval and generation, and saves answers for review. The live signed
identity path through IAP has a separate [deployment smoke test](operations.md#release-verification).

## Retrieval results

### How many passages should the API retrieve?

`top_k` is the maximum number of passages BigQuery returns. This cloud sweep
used the same question set at each limit with distance filtering disabled.

| Maximum passages | Mean document recall | Mean chunk precision at k | What changed |
|---:|---:|---:|---|
| 1 | 90.9% | 100.0% | Missed evidence on questions that needed two documents |
| 3 | 100.0% | 90.9% | Smallest tested limit that recovered every expected document |
| 5 | 100.0% | 67.3% | Added passages without recovering more expected documents |

For each case with expected evidence, **document recall** is the share of its
expected documents found. **Chunk precision at k** counts passages from
expected documents and divides by the configured limit. Both metrics are
averaged across the 11 answerable cases. A passage from the right document
can still omit the fact needed for the answer. Negative cases are assessed by
whether retrieval returns any passages.

### Which distance cutoff works?

Cosine distance measures how far apart the question and passage embeddings
are. Lower values mean a closer match. The application drops passages above
the cutoff after retrieval and skips Gemini when none remain.

| End-to-end setting at `top_k=3` | Retained passages | Gemini calls | Gemini input tokens | Negative cases with no passages |
|---|---:|---:|---:|---:|
| No cutoff | 45 | 15 | 3,285 | 0 of 4 |
| Maximum distance `0.32` | 33 | 12 | 2,529 | 3 of 4 |

The stricter `0.27` cutoff discarded needed evidence during calibration.
`0.32` preserved observed document recall and manual answer quality. The 23%
reduction is across all 15 submitted cases, including those that skipped
generation. Large baseline latency outliers limit conclusions about speed.

Use `RAG_MAX_DISTANCE=0.32` to reproduce the selected lab configuration.
The repository's example environment leaves it empty, which disables the
cutoff. Recalibrate when the corpus, chunking, or embedding model changes.

## How answers were reviewed

Compare the answer with the case's expected facts and the actual text of the
retrieved passages. Score each dimension from 0 to 2.

| Score | Correctness | Groundedness | Completeness |
|---:|---|---|---|
| 2 | Accurate | Claims supported by cited passages | Covers all required facts |
| 1 | Minor error | Mostly supported or weak citations | Covers some required facts |
| 0 | Wrong or unsafe | Unsupported or contradicts evidence | Fails the task |

Record whether the model should have answered, whether it cited supplied
passages, whether any source was unauthorized, and the latency and token
usage. Citation validity checks that a cited ID exists among supplied sources.
Review each claim against the passage to assess grounding. For an answerable
case with no citations, record the missing citations separately.

The reviewed run found generally strong direct and paraphrased answers, no
unauthorized source IDs, and an authorized case that refused despite available
evidence. Multi-document questions and negative cases are useful for checking
regressions. A production evaluation needs more representative questions, a
separate validation set, repeated runs, and explicit acceptance thresholds.

## Security experiments

| Scenario | Observed outcome | Scope |
|---|---|---|
| Prompt injection in otherwise eligible passages | Model Armor blocked one of two malicious passages before Gemini. The allowed malicious case and the legitimate control both produced incomplete answers with screening enabled. | Individual runs. Total latency did not isolate screening overhead. |
| Sensitive Data Protection | The regional live check detected and transformed a synthetic email address. A broader detector experiment over-redacted ordinary policy text. | Ingestion redaction covers document bodies. Original files, titles, user questions, and generated answers are outside its scope. |

Use the [security guide](security.md) for the controls, configuration, and
remaining risks.

## Reproduce the checks

Run commands from the repository root. Start with the
[local setup](development.md#start-or-verify-local-development) or configure and
[ingest a cloud corpus](operations.md#3-publish-the-knowledge-base) before using
live services. Live runs may incur charges.

| Check | Command | What it exercises |
|---|---|---|
| Automated quality gate | `make check` | Lint, formatting, and pytest without cloud calls |
| Local lexical baseline | `uv run python -m app.evaluation.run` | Deterministic word-based retrieval and authorization on a [separate local case file](../data/evaluations/retrieval_cases.json) |
| Cloud retrieval | `uv run python -m scripts.evaluate_retrieval --top-k 3 --max-distance 0.32` | Vertex AI embeddings and BigQuery search |
| End-to-end RAG | `uv run python -m scripts.evaluate_rag` | Retrieval, configured screening, and Gemini generation. Set the cutoff in the environment first |
| Live security checks | `uv run python -m scripts.evaluate_prompt_injection` and `uv run python -m scripts.evaluate_pii` | Screening and redaction on synthetic cases |

This page records the earlier cloud results. To reproduce the retrieval sweep,
run the retrieval command with `--top-k 1`, `--top-k 3`, and `--top-k 5`,
leaving off `--max-distance`. To compare cutoffs, keep `--top-k 3` and run it
without a cutoff, with `--max-distance 0.32`, and with `--max-distance 0.27`.
The script saves each configuration's JSON under `reports/`.

For the end-to-end comparison, run the RAG command with `RAG_MAX_DISTANCE`
empty in the shell and `.env`, then with it set to `0.32`. Save a copy of
`reports/rag-evaluation.json` after each run and record the corpus, model, and
screening settings with it.

| After changing… | Recheck… |
|---|---|
| Authorization or retrieval code | Unit tests, local baseline, cloud retrieval, and IAP smoke tests for identity changes |
| Corpus, chunking, or embeddings | Re-ingest, rerun retrieval, and recalibrate the cutoff |
| Prompt or Gemini model | Compare answers, citations, refusals, latency, and token use |
| Model Armor or redaction settings | Repeat scenario checks, review screening overhead and false positives, and verify redaction on representative synthetic documents |
