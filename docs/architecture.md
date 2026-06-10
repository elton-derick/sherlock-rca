# Architecture

## Design principles

1. **The on-call engineer is in charge.** Sherlock writes drafts; it never auto-resolves, restarts, or rolls back. Every artifact is editable.
2. **Every claim is cited.** A statement like "p99 latency spiked at 03:14 UTC" must link to the exact PromQL that produced it. Hallucinations without a tool-call trace are treated as bugs.
3. **Bounded tool surface.** All external I/O goes through MCP servers. Each tool has an explicit allowlist (services, namespaces, time windows). No shell, no `kubectl exec`.
4. **Multi-signal by default.** Logs catch error messages, metrics catch saturation/throughput, traces catch causality, code catches "what changed five minutes ago." We need all four.
5. **Memory > Cleverness.** The single most valuable thing Sherlock does is say *"this looks like INC-1842."* Optimise hard for retrieval quality.

## The graph

Implemented in `src/sherlock/orchestrator/graph.py` with `langgraph.graph.StateGraph` and the `Send` API for fan-out.

```
triage
  └─▶ supervisor (decides which specialists to dispatch and the time window)
        └─▶ Send([logs_agent, metrics_agent, traces_agent, code_agent])  -- parallel
              └─▶ join → correlator → graphrag_retriever → postmortem_writer → END
```

`IncidentState` carries (excerpt):

| Field            | Notes                                              |
| ---------------- | -------------------------------------------------- |
| `alert`          | Raw alert payload                                  |
| `triage`         | Normalised service, severity, time window, hypothesis |
| `evidence`       | List of `Evidence` (signal, source, query, summary) |
| `similar_incidents` | Top-k from GraphRAG with similarity & links     |
| `timeline`       | Ranked events `[(t, kind, summary, source)]`       |
| `root_causes`    | Ranked hypotheses with confidence + supporting evidence ids |
| `postmortem_md`  | Rendered markdown                                  |

Each specialist returns a `list[Evidence]`. The supervisor never lets a specialist call another specialist — only the supervisor fans out, only the correlator merges.

## MCP servers

| Server      | Tools (callable)                                                      |
| ----------- | --------------------------------------------------------------------- |
| `loki`      | `logql_range`, `label_values`, `top_error_signatures`                 |
| `prometheus`| `promql_instant`, `promql_range`, `top_movers`                        |
| `tempo`     | `search_traces`, `slow_spans`, `service_dependency_edges`             |
| `github`    | `deploys_in_window`, `pr_diff`, `recent_merges_for_service`           |

Each is a standalone process; in dev they are co-hosted in `mcp_servers/__main__.py`. Tools accept a `tenant`/`service` allowlist enforced at the MCP layer, not at the agent layer, so a prompt-injected agent cannot exfiltrate another tenant's data.

## GraphRAG memory

See [graphrag.md](graphrag.md). Briefly:

- Past postmortems are parsed into `(Incident)-[:CAUSED_BY]->(Cause)`, `(Incident)-[:AFFECTED]->(Service)`, `(Incident)-[:SYMPTOM]->(Symptom)`.
- A symptom embedding index (pgvector inside Neo4j 5 with the GenAI plugin) supports nearest-neighbour retrieval on the alert summary.
- Retrieval is hybrid: top-k by symptom embedding, then graph-expand to incidents that share the affected service or upstream dependency.

## Correlator

The correlator is the only node that uses a strong model. Its job:

1. Merge `Evidence` from all specialists onto a single timeline (deduped, sorted by ts).
2. Cross-reference against `similar_incidents`.
3. Produce 1–3 ranked root-cause hypotheses with **explicit evidence-id citations**.

The prompt forbids any claim without a citation; outputs that fail validation are sent back once with the violations, then dropped.

## Postmortem writer

Renders a Google-SRE-style template via Jinja2: summary, impact, timeline, root cause, contributing factors, what went well, action items. Output is markdown; the writer can either:

- POST to a Slack channel as a snippet, or
- Open a PR in the runbook repo (`postmortems/INC-XXXXX.md`).

## Observability

Sherlock instruments itself with OpenTelemetry; spans land in the very same Tempo it queries. That's deliberate — eating our own dog food means we notice regressions immediately when an investigation gets slow.

## Failure modes

- **MCP server down:** the specialist returns `Evidence(kind="degraded", note="…")` and the correlator proceeds with a confidence penalty.
- **No similar incidents:** the writer falls back to a "first-of-its-kind" template that asks the on-call engineer to fill in two extra fields.
- **LLM rate limit:** specialists are retried with exponential backoff; the supervisor degrades to a single-signal investigation rather than failing the whole run.
