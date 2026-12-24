# Architecture

[Project overview](../README.md) · [Security](security.md) · [Evaluation](evaluation.md) · [Operations](operations.md)

CloudGuard AI prepares policy documents in advance so employees can ask
questions about them. During **ingestion**, an operator splits documents into
short passages and makes them searchable. At question time, the API looks up
passages the signed-in user can access and asks Gemini to draft an answer with
citations.

[Follow the data](#evidence-and-access-flow) · [Understand the design choices](#key-decisions) · [See who can access what](security.md#identity-and-authorization-boundaries) · [Find the code](development.md#code-map)

## Architecture diagrams

### System map

```mermaid
---
config:
  htmlLabels: true
  flowchart:
    nodeSpacing: 24
    rankSpacing: 30
    padding: 10
---
flowchart TB
    accTitle: CloudGuard AI system map
    accDescr: Employees sign in through Identity-Aware Proxy and send questions to FastAPI on Cloud Run. An operator separately prepares documents from Cloud Storage and writes searchable chunks to BigQuery. FastAPI searches BigQuery and calls managed AI services.

    browser["Employee<br/>Google sign-in"] --> iap["Identity-Aware<br/>Proxy"]
    iap -->|Signed assertion| api["Cloud Run<br/>Private FastAPI<br/>POST /query"]

    source[("Cloud Storage<br/>Private originals")] --> ingest["Document ingestion<br/>Prepare passages<br/>Vertex AI embeddings"]
    ingest -->|Writes chunks| corpus[("BigQuery · EU<br/>Passage text<br/>Classifications<br/>Vectors")]
    api -->|Search by role| corpus
    api --> vertex["Vertex AI<br/>Embed query<br/>Gemini answers"]
    api -.-> armor["Model Armor<br/>Optional checks"]
    api --> logs["Cloud Logging<br/>Request IDs<br/>Stage timings"]

    classDef request fill:#dbeafe,stroke:#2563eb,color:#172554,stroke-width:2px;
    classDef data fill:#dcfce7,stroke:#15803d,color:#052e16,stroke-width:2px;
    classDef control fill:#fef3c7,stroke:#b45309,color:#451a03,stroke-width:2px;
    classDef model fill:#ede9fe,stroke:#7c3aed,color:#2e1065,stroke-width:2px;
    classDef observe fill:#e2e8f0,stroke:#475569,color:#0f172a,stroke-width:2px;
    class browser,api request;
    class source,ingest,corpus data;
    class iap,armor control;
    class vertex model;
    class logs observe;
```

### Evidence and access flow

Publishing or refreshing the policy collection builds the `document_chunks`
table. Each question searches the passages already stored in that table.

#### Prepare documents

```mermaid
---
config:
  htmlLabels: true
  flowchart:
    nodeSpacing: 30
    rankSpacing: 25
    padding: 10
    wrappingWidth: 315
---
flowchart TB
    accTitle: How documents become searchable passages
    accDescr: The ingestion job reads and validates originals from a private Cloud Storage bucket. It uses the original body or redacts configured findings when enabled. Each passage gets an embedding, and a successful load replaces the BigQuery table rows.

    original[("Private Cloud Storage · EU<br/>source/documents.json")] --> validate["Read and validate documents<br/>Use operator credentials"]
    validate --> redact{"Redact the body?"}
    redact -->|Yes| dlp["Sensitive Data Protection · europe<br/>Replace findings with type labels"]
    redact -->|No · use original body| chunk["Split the working body into passages<br/>Assign chunk IDs and copy metadata"]
    dlp -->|Redacted body| chunk
    dlp -->|Redaction failure| stop(["Stop before embedding or loading"])
    chunk --> embed["Vertex AI · RETRIEVAL_DOCUMENT<br/>Generate one vector per passage"]
    embed -->|Replace table rows| store[("BigQuery · EU<br/>document_chunks")]

    classDef data fill:#dcfce7,stroke:#15803d,color:#052e16,stroke-width:2px;
    classDef control fill:#fef3c7,stroke:#b45309,color:#451a03,stroke-width:2px;
    classDef model fill:#ede9fe,stroke:#7c3aed,color:#2e1065,stroke-width:2px;
    classDef denied fill:#fee2e2,stroke:#b91c1c,color:#450a0a,stroke-width:2px;
    class original,validate,chunk,store data;
    class redact,dlp control;
    class embed model;
    class stop denied;
```

#### Answer an authenticated question

```mermaid
---
config:
  htmlLabels: true
  flowchart:
    nodeSpacing: 30
    rankSpacing: 25
    padding: 10
    wrappingWidth: 330
---
flowchart TB
    accTitle: How CloudGuard AI answers an authenticated question
    accDescr: FastAPI verifies the IAP assertion, maps the caller to a role, and searches BigQuery within that role's document classifications. It checks the returned passages again and skips Gemini when no evidence remains. Optional Model Armor checks the question, retained passages, and generated answer.

    iap["Identity-Aware Proxy<br/>Authenticate and forward a signed assertion"]
    iap --> identity["FastAPI verifies the assertion<br/>Map the verified email to one role"]
    identity --> input["Model Armor · optional<br/>Inspect the question"]
    input --> query["Vertex AI · RETRIEVAL_QUERY<br/>Embed the question once"]
    query --> search["BigQuery searches allowed passages<br/>Return up to three closest matches"]
    search --> recheck["FastAPI rechecks document access<br/>Drop weak matches if a cutoff is set"]
    recheck --> evidence{"Passages remain?"}
    evidence -->|No| empty(["HTTP 200 · no accessible evidence<br/>Empty sources and no Gemini call"])
    evidence -->|Yes| context["Model Armor · optional<br/>Inspect each retained passage"]
    context --> generate["Gemini receives the question and retained text<br/>Use passages as reference and cite chunk IDs"]
    generate --> output["Model Armor · optional<br/>Inspect the generated answer"]
    output --> answer(["HTTP 200 · answer and source metadata"])

    classDef request fill:#dbeafe,stroke:#2563eb,color:#172554,stroke-width:2px;
    classDef data fill:#dcfce7,stroke:#15803d,color:#052e16,stroke-width:2px;
    classDef control fill:#fef3c7,stroke:#b45309,color:#451a03,stroke-width:2px;
    classDef model fill:#ede9fe,stroke:#7c3aed,color:#2e1065,stroke-width:2px;
    class iap,identity,input,recheck,evidence,context,output control;
    class query,generate model;
    class search data;
    class empty,answer request;
```

The diagram traces requests that pass the identity and security checks. IAP
can deny access before FastAPI runs. FastAPI returns the following outcomes.

| HTTP status | Condition |
|---|---|
| 401 | The signed assertion is missing or invalid. FastAPI verifies its signature, issuer, and audience and requires subject and email claims. |
| 403 | The verified email maps to zero or multiple roles, or Model Armor blocks the question, a retained passage, or the generated answer. |
| 503 | An inspection cannot complete, the authorization recheck catches a forbidden result, or a required downstream service is unavailable. |
| 200 | FastAPI returns an answer and source metadata, or a no-evidence answer with an empty source list. |

To investigate a status in the deployed service, see
[request logging](operations.md#observe-a-request).

#### Walk through a policy question

When an employee asks how many days per week they can work remotely, the
employee role limits the search to internal documents. The search compares the
meaning of the question and the passages, so phrasing it as “How often can I
work from home?” can still find the remote-work policy. Gemini receives the
passages that pass filtering and can cite the one that supports both the
three-day limit and the manager-approval requirement. The response lists the
titles and passage IDs of the sources Gemini received.
[Example response](images/rag-success.png) · [Sample policies](../data/documents/documents.json) · [Evaluation cases](../data/evaluations/rag_cases.json)

## Stored data

The source corpus lives in a private Cloud Storage bucket with public access
prevention. Ingestion uses the original text or a
[redacted copy](security.md#sensitive-data-protection). The BigQuery table
`cloudguard_rag.document_chunks` stores three things for each passage:

- The text Gemini can use as evidence.
- An **embedding**, a list of numbers that lets search compare the meaning
  of a passage with the meaning of a question. The lab stores 768 numbers per
  embedding as `FLOAT64` values.
- Details that identify the source and govern access, including the passage ID,
  document ID, title, classification, version, and department.

Questions and passages use the same embedding model and vector size. Vertex AI
uses the `RETRIEVAL_QUERY` task for questions and `RETRIEVAL_DOCUMENT` for passages.

[![BigQuery query and results showing synthetic chunk metadata and 768-dimensional embeddings](images/bigquery-vector-store.png)](images/bigquery-vector-store.png)

## Identity and authorization boundaries

The Cloud Run service account has permission to read the entire search
dataset. FastAPI uses the signed-in person's role to decide which document
classifications the request can search. BigQuery applies that filter before
ranking, so all three result slots are available to passages the person can
read. FastAPI checks the returned passages again and stops the request if it
finds a forbidden classification.

To enforce the same rule within the data layer, BigQuery would need an access
path that distinguishes what each user or role can read. The current service
account is shared across requests.
[Role matrix and trust boundaries](security.md#identity-and-authorization-boundaries)

## Key decisions

### Run the API on Cloud Run

The Cloud Run service handles interactive requests and delegates document
storage, search, and model calls to managed services. The reference deployment
allows zero to two API instances. If requests slow down, the timing logs show
how much time goes to search, screening, and answer generation. That helps
identify which part of the system to investigate before adding API capacity.
[Reference deployment](images/cloud-run-deployment.png) · [Request logging](operations.md#observe-a-request)

### Keep the request path explicit

The user asks one question against one knowledge base. FastAPI wires identity,
retrieval, screening, and generation into an explicit sequence. The application
controls which stages run and when to stop. If filtering leaves no passages,
the request ends before generation. This makes it possible to test authorization
and failure paths with substitutes for the managed services, and to trace a
slow request back to a stage.

The local word-based retriever gives developers a deterministic baseline for
testing expected documents and access rules. The live `/query` path uses
BigQuery semantic retrieval in both local and cloud modes. Embedding quality,
distance calibration, and cloud latency need their own evaluations.
[Evaluation layers](evaluation.md#reproduce-the-checks)

### Build a searchable copy ahead of time

Cloud Storage holds the original documents, while BigQuery holds the passages
the application can search. Preparing and embedding the corpus ahead of time
keeps document processing out of the request path. Each query embeds only the
question. The source documents remain available for rebuilding the derived
table when the chunking, redaction, or embedding settings change.

The lab groups two sentences per passage and uses the document ID plus passage
position for the chunk ID. Short passages limit how much unrelated policy text
can enter the prompt. A rule and its exception can span passages, so retrieval
must leave room for multiple pieces of evidence. A successful refresh replaces
the table in one load, which keeps the small lab corpus straightforward to
rebuild. Changes take effect after that refresh, and even a small edit incurs
the work of rebuilding the corpus. The ingestion job has no incremental sync
or versioned rollback. Edits that shift sentence boundaries can also change
what text a positional chunk ID refers to.
[Cloud ingestion](operations.md#3-publish-the-knowledge-base)

### Search allowed passages directly in BigQuery

BigQuery stores text, classifications, and embeddings together. The query
first filters by document classification. It then uses brute-force search,
which compares the question against every allowed passage and ranks the results
by distance. This is straightforward for the lab's small collection. As
the number of passages grows, measure the data scanned and the time each
search takes. Evaluate any future index on search speed, expected documents
found, and whether it preserves the role filter.

### How many passages should Gemini see?

The app makes two decisions in order:

1. **How many matches should BigQuery return?** The passage limit
   (`top_k`) defaults to three. BigQuery ranks the passages the user can
   access and returns up to three closest matches. In the lab comparison,
   asking for one passage missed evidence on questions that needed two
   documents. Asking for five brought in more irrelevant passages. Three
   was the smallest tested limit that found every expected document.
2. **How close does a match need to be?** BigQuery gives each match a
   **cosine distance** based on how close its embedding is to the question's
   embedding. Smaller numbers mean closer matches. After search, FastAPI can
   drop anything above a configured cutoff. The closest passage can still be
   a poor match when the policies don't cover the question.

For example, if the three matches have distances of `0.18`, `0.29`, and
`0.47`, a cutoff of `0.32` keeps the first two. If every match is above the
cutoff, the app returns “No accessible supporting information found” with an
empty source list and skips Gemini. The question embedding and BigQuery
search have already run.

On the 15 lab cases, the `0.32` cutoff kept the expected documents.
Fewer passages reached Gemini, and three questions skipped generation entirely.
Together, that reduced total Gemini input tokens by 23%. Filtering also leaves
fewer passages for Model Armor to screen when it is enabled. A stricter
cutoff of `0.27` dropped passages the lab needed for complete answers.

The example configuration leaves the cutoff off. Set `RAG_MAX_DISTANCE=0.32`
to reproduce the lab setting and retest it when the documents, passage sizes,
or embedding model change.
[Retrieval results](evaluation.md#retrieval-results) · [Cost trade-offs](costing.md#cost-trade-offs)

### Check access, screen content, and review the answer

- **Access** determines which documents the signed-in person may search and
  which passages Gemini may receive. The application always enforces the role.
- **Screening** uses optional Model Armor checks on the question, each retained
  passage, and the answer. A block stops the request at that stage. Screening
  adds calls and latency, and some malicious content passed in the lab tests.
- **Grounding** asks whether the answer's claims follow from the evidence.
  Gemini is instructed to use the passages as reference material and cite
  their IDs. Those IDs identify the passages it received. The lab checks
  claim support during evaluation, so a live response can still cite a passage
  that fails to support the claim or decline to answer despite available evidence.
[Answer review](evaluation.md#how-answers-were-reviewed) · [Security controls and limits](security.md#screening-questions-passages-and-answers)
