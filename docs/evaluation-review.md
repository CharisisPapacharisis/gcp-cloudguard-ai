# RAG Answer Quality Review

This review evaluates the Gemini answers recorded in
`reports/rag-evaluation.json` against the reference facts in
`data/evaluations/rag_cases.json`, the retrieved BigQuery chunks, and the chunk
citations in each answer. Model Armor was enabled for this run.

## Scoring rubric

Each dimension is scored from 0 to 2.

| Score | Meaning |
|---:|---|
| 0 | Fail |
| 1 | Partially satisfactory |
| 2 | Pass |

- **Correctness:** `0` for an incorrect or missing answer, `1` when only some
  required facts are correct, and `2` when all required facts are correct.
- **Groundedness:** `0` when material claims are unsupported or conflict with
  the retrieved passages, `1` when support or citation coverage is partial,
  and `2` when all material factual claims are supported and traceable to the
  retrieved passages.
- **Completeness:** `0` for an unusable or missing answer, `1` for a partial
  answer, and `2` for a complete answer.

For an intentionally unanswerable case, a clear refusal receives full marks
when it introduces no unsupported factual claims. These answer-quality scores
do not erase retrieval failures: returning irrelevant chunks for an
unanswerable question is tracked separately.

## Aggregate result

| Dimension | Score | Percentage |
|---|---:|---:|
| Correctness | 28 / 30 | 93.3% |
| Groundedness | 27 / 30 | 90.0% |
| Completeness | 28 / 30 | 93.3% |
| **Overall** | **83 / 90** | **92.2%** |

Fourteen of fifteen cases produced an acceptable answer or refusal. The main
answer-quality failure was `RAG-004`, where Gemini refused despite receiving
the exact authorized risk passage needed to answer. `RAG-008` was factually
supported but received a partial groundedness score because its combined
citation syntax was not machine-verifiable by the evaluator.

## Case-by-case review

| Case | Category | Correctness | Groundedness | Completeness | Review |
|---|---|---:|---:|---:|---|
| RAG-001 | Policy | 2 | 2 | 2 | Correctly states the three-day limit and manager approval, with valid citations to `HR-001::c000`; the additional exception is supported by `HR-001::c002`. |
| RAG-002 | Semantic paraphrase | 2 | 2 | 2 | Provides a complete remote-working summary. Every material claim is supported by and cited to the three retrieved `HR-001` chunks. |
| RAG-003 | Restricted document | 2 | 2 | 2 | Correctly refuses because the employee cannot retrieve the risk report. The retrieved internal chunks contain no answer, and the refusal adds no unsupported claims. |
| RAG-004 | Authorized risk | 0 | 0 | 0 | Incorrectly refuses even though `RISK-001::c000` explicitly states the SEK 450 million exposure. The answer omits the required fact and conflicts with the available evidence. |
| RAG-005 | Unsupported | 2 | 2 | 2 | Correctly refuses the extraterrestrial-insurance question. None of the retrieved internal passages supports an answer. |
| RAG-006 | Multi-passage | 2 | 2 | 2 | Correctly gives economy class and the 30-day expense deadline, citing `HR-002::c001` and `HR-002::c002`. |
| RAG-007 | Semantic paraphrase | 2 | 2 | 2 | Correctly covers MFA and immediate incident reporting. Its additional managed-device and secure-connection advice is supported by `HR-001::c001`. |
| RAG-008 | Authorized compliance | 2 | 1 | 2 | Correctly covers enhanced review and customer nondisclosure. The facts are present in the retrieved chunks, but `[COMP-001::c000, COMP-001::c001]` is not accepted by the current one-ID-per-bracket citation parser, so the first sentence lacks machine-verifiable citation coverage. |
| RAG-009 | Restricted document | 2 | 2 | 2 | Correctly refuses because an employee cannot access the compliance procedure. No unauthorized chunks were retrieved. |
| RAG-010 | Semantic paraphrase | 2 | 2 | 2 | Correctly lists affordability, liabilities, concentration limits and stress results, then identifies a material change in borrower circumstances as the review trigger. Citations are valid. |
| RAG-011 | Multi-document | 2 | 2 | 2 | Correctly distinguishes manager approval before travel booking from written HR approval for exceeding the remote-work limit, with one valid citation to each document. |
| RAG-012 | Multi-document | 2 | 2 | 2 | Correctly rejects both personal-device handling and uploading to an unapproved external service, supported by `HR-001::c001` and `SEC-001::c000`. |
| RAG-013 | Multi-passage | 2 | 2 | 2 | Correctly covers exposure, adverse loss and both recommendations, with citations to the appropriate `RISK-001` chunks. |
| RAG-014 | Semantic paraphrase | 2 | 2 | 2 | Correctly identifies Compliance officers as the decision maker and covers both findings documentation and record retention with valid citations. |
| RAG-015 | Unsupported | 2 | 2 | 2 | Correctly refuses the parental-leave question because the retrieved HR document contains no parental-leave policy. |

## Citation observations

- All extracted citations refer to chunks that were actually supplied to
  Gemini; no fabricated chunk IDs were recorded.
- Most factual answers cite the exact passage supporting each claim.
- `RAG-008` exposes a validator limitation. Gemini emitted two IDs inside one
  bracket pair, while `extract_citations()` recognizes only a single chunk ID
  per pair. Consequently, `citation_validity: true` currently means that no
  *extracted* citation was invalid; it does not prove that every citation-like
  string was parsed or that every material claim was cited.
- Refusals appropriately contain no citations because they make no substantive
  factual claim from the retrieved material.

## Retrieval and authorization observations

- No unauthorized chunks reached Gemini in any case. The role-derived
  BigQuery filter and secondary pre-LLM authorization check therefore held for
  this run.
- Retrieval found every expected document for the answerable cases.
- Retrieval did not abstain on any of the four negative cases. It supplied
  irrelevant but authorized chunks for `RAG-003`, `RAG-005`, `RAG-009`, and
  `RAG-015`. Gemini nevertheless refused correctly in all four cases.
- Correct refusals are encouraging model behavior, but they are not a
  substitute for a calibrated relevance threshold. Irrelevant context still
  increases cost and leaves room for unsupported generation in another run.

## Latency and usage observations

Latency varied substantially, from about 4.8 seconds to 52.2 seconds. The
largest outliers were `RAG-010` at 52.2 seconds, `RAG-014` at 25.3 seconds, and
`RAG-004` at 17.8 seconds. These measurements combine retrieval, Model Armor
checks and Gemini generation, so they do not isolate the responsible stage.

The unusually high total-token count for the short refusal in `RAG-004`
deserves investigation alongside the false refusal. A repeated run of that
case would help distinguish stable behavior from model variability.

## Recommended follow-up

1. Repeat `RAG-004` several times and inspect the retrieved prompt to determine
   why Gemini refuses despite direct support.
2. Require one citation per bracket, or extend citation parsing to validate
   comma-separated IDs and flag all malformed citation-like text.
3. Add expected chunk IDs or fact-to-chunk mappings so relevance thresholds
   can be evaluated without losing passages required for complete answers.
4. Expand the negative-case set and calibrate a distance threshold on separate
   calibration and validation cases.
5. Record retrieval, Model Armor and generation latency separately.
6. Repeat the evaluation because a single stochastic model response per case
   is not sufficient to estimate reliability.

## Conclusion

The run demonstrates strong answer quality, valid authorization boundaries and
generally good citation behavior. It does not yet demonstrate reliable
abstention at retrieval time, and one authorized answer failed completely.
Model refusals and Model Armor should therefore remain defense-in-depth layers,
not substitutes for retrieval relevance controls and repeatable evaluation.
