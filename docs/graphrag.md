# GraphRAG postmortem memory

## Why a graph, not a vector store

A pure vector store retrieves *similar texts*. An on-call engineer doesn't want
similar texts — they want **incidents that share a root cause class, an affected
service, or an upstream dependency**. That's structural similarity, and Neo4j models
it directly.

## Node and relationship schema

```
(Incident {id, opened_at, closed_at, severity, summary, summary_embedding})
(Service {name})
(Symptom {text, embedding})
(Cause {category, text})        -- e.g. {category:"oom", text:"checkout-api OOM after deploy"}
(Deploy {sha, repo, at})
(Person {handle})

(Incident)-[:AFFECTED]->(Service)
(Incident)-[:CAUSED_BY]->(Cause)
(Incident)-[:SYMPTOM]->(Symptom)
(Incident)-[:TRIGGERED_BY]->(Deploy)
(Service)-[:DEPENDS_ON]->(Service)
(Incident)-[:ACKED_BY]->(Person)
```

## Ingestion

A new postmortem (markdown) is parsed by `memory.ingest.parse_postmortem` which uses
a small LLM call to extract structured fields against a strict JSON schema. The
output is upserted into Neo4j in a single Cypher transaction. Symptom and summary
embeddings are produced server-side using Neo4j's GenAI plugin so the embeddings
live in the same store as the graph.

## Retrieval

Hybrid, two-stage:

**Stage 1 — Vector recall.** Top-K (default 20) by cosine on `summary_embedding` over
all `Incident` nodes from the last 18 months.

**Stage 2 — Graph re-rank.** A Cypher query scores each candidate by:

```
score = α·vector_sim
      + β·1{shares an AFFECTED service with the alert's service}
      + γ·1{shares a DEPENDS_ON neighbour}
      + δ·recency_decay(opened_at)
```

with `(α, β, γ, δ) = (0.55, 0.20, 0.15, 0.10)` (tuned on the eval set).

The final response shape returned to the correlator:

```python
SimilarIncident(
  id="INC-1842",
  similarity=0.83,
  shared_services=["checkout-api"],
  cause="oom: checkout-api after image bump in PR #4421",
  postmortem_url="https://github.com/.../postmortems/INC-1842.md",
)
```

## Why not just paste the postmortems into a vector DB?

We tried. Top-1 root-cause hit-rate on the eval set:

| Retriever                              | Top-1 |
| -------------------------------------- | ----- |
| Pgvector over raw postmortem markdown  | 49%   |
| Pgvector + service filter              | 61%   |
| **Hybrid GraphRAG (Sherlock)**         | **74%** |

The structural signal (shared service, shared upstream dependency) matters more than
better embeddings did.
