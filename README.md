# CloudGuard AI

CloudGuard AI is a Google Cloud lab for an internal policy assistant. It
answers questions from company documents, cites the passages behind the answer,
and uses the signed-in person's role to decide which documents can be searched.

The setting is Northstar Financial, a fictional financial institution. Imagine
an employee looking up the remote-work policy, a risk analyst checking a
quarterly exposure report, and a compliance officer reviewing an escalation
procedure. They use the same assistant, but each role has access to a
different set of synthetic documents.

[See an answer](#see-a-question-answered) · [What the project showcases](#what-the-project-showcases) · [What the lab showed](#what-the-lab-showed) · [Try it yourself](#try-it-yourself)

## See a question answered

An employee submits this JSON to `POST /query`:

```json
{"question": "How many days per week can employees work remotely?"}
```

The response says employees can work remotely **up to three days per week
with manager approval**. The citation points to a specific passage in the
remote-work policy. The response also lists the titles and IDs of the
passages supplied to Gemini, so you can trace the answer back to its source.

[![HTTP 200 response with a synthetic remote-work policy answer and source chunks](docs/images/rag-success.png)](docs/images/rag-success.png)

Now try a question about confidential credit risk exposure. An employee's
search excludes the restricted risk report. A risk analyst asking the same
question can retrieve it. If no eligible passage remains after filtering,
the API returns a no-evidence message and skips Gemini.
[The two role-based test cases](data/evaluations/rag_cases.json) · [Role matrix](docs/security.md#identity-and-authorization-boundaries)

## What the project showcases

- **Answers you can trace to policy.** Gemini drafts an answer from the
  passages the application retrieved, with instructions to cite specific
  passages and say when the evidence is insufficient. The evaluation checks
  whether the passages actually support the answer.
- **Document permissions enforced before generation.** The app verifies the
  user's identity, applies the role's permissions before search ranking, and
  checks the returned passages again before handing them to the model. The lab
  also exercises optional content screening at the question, passage, and
  answer stages.
- **A service you can deploy, observe, and evaluate.** The repository includes
  a FastAPI service, synthetic documents and test cases, Terraform for cloud
  infrastructure, and a Docker release workflow. Request logs show timing by
  stage and available Gemini token counts. The guides show how to reproduce
  the checks and estimate the cost of a pilot.
  [Deployment](docs/operations.md) · [Request logs](docs/operations.md#observe-a-request) · [Pilot costing](docs/costing.md#worked-estimate)

## How it works

1. **Prepare the knowledge base.** An operator reads documents from private
   Cloud Storage, splits them into passages, and uses Vertex AI to create
   embeddings, which are numerical representations used to compare meaning.
   BigQuery stores each passage, its embedding, and its classification.
2. **Enforce access.** Identity-Aware Proxy (IAP) handles sign-in. FastAPI
   verifies the signed identity and maps the user to a role. BigQuery searches
   only the classifications that role can access, and FastAPI rechecks each
   returned passage before using it.
3. **Answer from evidence.** Gemini receives the question and the retained
   passages. Fetching relevant text before asking the model to answer is
   called **retrieval-augmented generation (RAG)**. When enabled, Google Cloud
   Model Armor screens the question before search, the retained passages
   before generation, and the answer before it is returned.

See the [architecture diagrams and design decisions](docs/architecture.md)
for how the services fit together.

## What the lab showed

The cloud evaluation used **15 synthetic cases** covering straightforward
lookups, reworded questions, answers that needed multiple passages or
documents, and questions without evidence that the caller could access.

| What the lab checked | What happened |
|---|---|
| How many passages to retrieve | Three was the smallest tested limit that found every expected document across the 11 answerable cases. One passage missed evidence on questions that needed two documents. Five added irrelevant passages without finding more expected documents. |
| When to skip generation | With the limit still at three, a relevance cutoff preserved document recall on those cases. Across all 15 cases it reduced Gemini calls from 15 to 12 and input tokens from 3,285 to 2,529, a 23% reduction in input tokens. Three of the four cases without accessible evidence stopped before Gemini. |
| Whether the answer used the evidence well | Manual review found generally strong direct and reworded answers, and one answerable question received a refusal despite available evidence. One of the four cases without accessible evidence still kept irrelevant context. |
| How the access and screening checks behaved | The reviewed run returned no unauthorized source IDs. In a separate experiment, Model Armor blocked one of two tested passages with malicious instructions before Gemini. |

These are results from a small synthetic suite. Finding the expected document
is a retrieval result. Determining whether the answer is correct and complete
requires reading the cited passage and checking the claims. The 23% figure
measures Gemini input usage across the suite. A forecast for the whole service
also includes output tokens, search, screening, and hosting.
[Evaluation methods and results](docs/evaluation.md) · [Cost model](docs/costing.md)

Before a production pilot, the lab's main gaps are manually maintained role
lists, a shared dataset that relies on application access checks, and
grounding checks that currently happen during evaluation. More representative
questions and role-based smoke tests would help establish how the design
performs in a real organization.
[Security controls](docs/security.md)

## Try it yourself

- **Start without a cloud account.** Run the local quickstart to open the
  interactive API docs, check that the service starts, and run tests and the
  word-based retrieval evaluation on synthetic documents.
  [Local quickstart](docs/development.md#start-or-verify-local-development)
- **Try the signed-in experience.** Deploy the lab to your own Google Cloud
  project, ingest the bundled policy documents, and submit the remote-work
  question from the interactive API docs. The live path uses managed services
  and can incur charges.
  [First deployment](docs/operations.md#first-deployment) · [Verify a live query](docs/operations.md#release-verification)

## Choose where to go next

| If you want to… | Read |
|---|---|
| Follow a question from sign-in to citations | [Architecture](docs/architecture.md#evidence-and-access-flow) |
| Review the controls and see where they fall short | [Security](docs/security.md) |
| See what was measured, what failed, and how to reproduce it | [Evaluation](docs/evaluation.md) |
| Size a pilot and explain the bill | [Costing](docs/costing.md) |
