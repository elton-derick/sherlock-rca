"""MCP clients used by specialist agents.

These call into the in-process MCP server tools. In production each is a separate
process and the LangGraph nodes talk to them via the MCP stdio/HTTP transport;
keeping a thin in-process shim here makes tests and dev runs trivial.
"""
from __future__ import annotations

from sherlock.mcp_servers import github_server, loki_server, prometheus_server, tempo_server


class _Client:
    pass


class logs_client(_Client):
    @staticmethod
    async def search_errors(service: str, window_minutes: int) -> list[dict]:
        return await loki_server.tool_search_errors(service, window_minutes)


class metrics_client(_Client):
    @staticmethod
    async def anomalies(service: str, window_minutes: int) -> list[dict]:
        return await prometheus_server.tool_anomalies(service, window_minutes)


class traces_client(_Client):
    @staticmethod
    async def slow_spans(service: str, window_minutes: int) -> list[dict]:
        return await tempo_server.tool_slow_spans(service, window_minutes)


class code_client(_Client):
    @staticmethod
    async def recent_changes(service: str, window_minutes: int) -> list[dict]:
        return await github_server.tool_recent_changes(service, window_minutes)
