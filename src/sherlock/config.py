from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM
    llm_provider: Literal["openai", "azure"] = "openai"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_strong_model: str = "gpt-4o"
    openai_embed_model: str = "text-embedding-3-small"
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2024-08-01-preview"

    # Observability backends
    loki_url: str = "http://localhost:3100"
    prometheus_url: str = "http://localhost:9090"
    tempo_url: str = "http://localhost:3200"

    # Code
    github_token: str = ""
    github_repo_allowlist: str = ""

    # Memory
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "sherlock"

    # Postgres
    postgres_dsn: str = "postgresql://sherlock:sherlock@localhost:5432/sherlock"

    # Delivery
    slack_bot_token: str = ""
    slack_default_channel: str = "#sherlock-demo"
    slack_signing_secret: str = ""
    postmortem_pr_repo: str = ""
    postmortem_pr_branch: str = "main"

    # Ingress
    pagerduty_webhook_secret: str = ""
    alertmanager_webhook_token: str = ""

    # Agent
    max_parallel_specialists: int = Field(default=4, ge=1, le=8)
    default_window_minutes: int = Field(default=30, ge=1)
    graphrag_top_k: int = Field(default=8, ge=1)

    # Observability
    otel_exporter_otlp_endpoint: str = ""
    otel_service_name: str = "sherlock"

    @property
    def repo_allowlist(self) -> set[str]:
        return {r.strip() for r in self.github_repo_allowlist.split(",") if r.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
