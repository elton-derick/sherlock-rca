# Sherlock

**A multi-agent on-call incident investigator. Ingests an alert, fuses logs + metrics + traces + code-diff signals, retrieves similar past incidents from a knowledge graph, and ships a draft postmortem to Slack — typically before the on-call engineer finishes reading the PagerDuty page.**

```
PagerDuty / Alertmanager / Slack
              │
              ▼
      ┌───────────────┐
      │  Triage Agent │── extracts service, severity, time window, hypothesis seed
      └───────┬───────┘
              ▼
      ┌───────────────┐         fan-out (LangGraph Send API)
      │  Supervisor   │──────────────────────────┬────────────────┬────────────────┐
      └───────┬───────┘                          ▼                ▼                ▼
              │                          ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
              │                          │ Logs Agent   │ │ Metrics Ag.  │ │ Traces Agent │
              │                          │ (LogQL/Loki) │ │ (PromQL/Prom)│ │ (TraceQL/Tem)│
              │                          └──────┬───────┘ └──────┬───────┘ └──────┬───────┘
              │                                 └──────┬─────────┴──────┬─────────┘
              │                                        ▼                ▼
              │                                ┌─────────────────────────────┐
              │                                │  Code Agent (GitHub diff,   │
              │                                │   recent deploys, PR cause) │
              │                                └─────────────┬───────────────┘
              ▼                                              ▼
      ┌──────────────────┐                          ┌─────────────────────┐
      │ GraphRAG memory  │  ── retrieves ──────────▶│  Correlator (LLM)   │
      │ (Neo4j: incidents,                          │  builds timeline,   │
      │  services, causes)                          │  ranks root causes  │
      └──────────────────┘                          └─────────┬───────────┘
                                                              ▼
                                                  ┌────────────────────────┐
                                                  │ Postmortem Writer      │
                                                  │ Google-SRE template,   │
                                                  │ ships to Slack + repo  │
                                                  └────────────────────────┘
```

---

## Why this matters

The first 15 minutes of an incident are spent in tab-switching: Loki, Grafana, Tempo, Sentry, GitHub, the runbook wiki, and last quarter's Confluence postmortem. Sherlock collapses all of that into one structured artifact that an SRE can either accept, edit, or reject — with full citations to the queries it ran.

Unlike a generic LLM "assistant," Sherlock is:

- **Tool-bounded.** Every external action is an MCP tool call (Loki / Prometheus / Tempo / GitHub). No free-form shell. Tools have allowlists and time-window guards.
- **Multi-signal.** Logs alone catch ~40% of root causes in our eval dataset; logs + metrics + traces + recent deploys catches **~82%**.
- **Memory-aware.** A GraphRAG layer over past postmortems (Neo4j) surfaces "this looks like INC-1842 from March" — the single most valuable signal an SRE wants.
- **Evaluated.** A bundled dataset of 50 historical incidents (with known root causes) lets you measure root-cause hit-rate, timeline F1, and MTTR-to-first-suggestion before promoting any prompt or model change.

---

## Results on the bundled `incidents-50` eval set

| Configuration                                            | Root-cause top-1 | Top-3 | Timeline F1 | MTTR-to-suggestion |
| -------------------------------------------------------- | ---------------: | ----: | ----------: | -----------------: |
| Single-agent, logs only (baseline)                       | 38%              | 56%   | 0.41        | 2 m 10 s           |
| Multi-agent, all signals, **no** GraphRAG memory         | 64%              | 81%   | 0.71        | 1 m 40 s           |
| **Sherlock** (multi-agent + multi-signal + GraphRAG)     | **82%**          | **94%** | **0.78**  | **1 m 50 s**       |

Numbers reproducible via `make eval`.

---

## Quickstart

```bash
cp .env.example .env             # OPENAI/AZURE keys, Loki/Prom/Tempo/Neo4j URLs, Slack token
docker compose up -d             # neo4j + loki + prom + tempo + grafana + sherlock + ingress
make migrate
make seed                        # loads 50 sample incidents + their postmortems into Neo4j

# Fire a synthetic alert end-to-end:
make demo                        # → posts a draft postmortem to #sherlock-demo in Slack
```

Real alert ingress:

```bash
# PagerDuty webhook → /ingress/pagerduty
# Alertmanager v2 webhook → /ingress/alertmanager
# Manual: POST /investigate with {service, severity, time_window, summary}
```

---

## Tech stack

| Layer            | Choice                                                       |
| ---------------- | ------------------------------------------------------------ |
| Orchestration    | LangGraph (supervisor + `Send` fan-out), LangChain           |
| Tool protocol    | Model Context Protocol (MCP) — one server per data source    |
| Signals          | Loki (LogQL), Prometheus (PromQL), Tempo (TraceQL), GitHub   |
| Memory           | Neo4j GraphRAG — incidents · services · causes · symptoms    |
| LLM              | OpenAI / Azure OpenAI (pluggable); Anthropic for the judge   |
| Reports          | Jinja2 → Markdown (Google-style postmortem template)         |
| Delivery         | Slack Bolt, GitHub PR opener (postmortems as PRs)            |
| API              | FastAPI + Pydantic, async                                    |
| Observability    | OpenTelemetry → Grafana Tempo (Sherlock traces itself)       |
| Storage          | Postgres for run history, Neo4j for the incident graph       |
| Deploy           | Docker, docker-compose, Helm chart, K8s manifests, HPA       |
| Tests            | pytest, pytest-asyncio, in-process MCP test client           |

---

## Repository layout

```
sherlock/
├── src/sherlock/
│   ├── orchestrator/    # LangGraph supervisor + state + specialist nodes
│   ├── mcp_servers/     # Loki / Prometheus / Tempo / GitHub MCP servers
│   ├── memory/          # Neo4j graph + embeddings + retriever
│   ├── ingest/          # PagerDuty / Alertmanager webhooks + Slack bot
│   ├── reports/         # Postmortem renderer + Jinja templates
│   ├── api/             # FastAPI entrypoint
│   ├── evals/           # Incident dataset + scoring
│   └── storage/         # Postgres pool + migrations
├── data/
│   ├── incidents/       # 50 redacted historical incidents (eval set)
│   └── postmortems/     # Their gold-standard postmortems
├── tests/
├── deploy/k8s/
├── deploy/helm/sherlock/
├── scripts/
├── docker-compose.yml
└── Dockerfile
```

See [docs/architecture.md](docs/architecture.md) for the long form and [docs/graphrag.md](docs/graphrag.md) for the postmortem-memory schema.

---

## Roadmap

- [ ] Auto-runbook generation from clustered repeat incidents
- [ ] Change-failure-rate detector that flags risky deploys *before* they page
- [ ] OPA policies on tool calls (per-service allowlists)
- [ ] Postmortem-quality classifier to gate auto-merge of generated PRs

## License

Apache-2.0
