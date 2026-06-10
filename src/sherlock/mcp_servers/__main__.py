"""Run all four MCP servers in one process (stdio multiplexer).

Each tool surface is also registered with the in-process shim used by the agents.
For deployment, set MCP_TRANSPORT=stdio (default) or http and run per-server.
"""
from __future__ import annotations

import asyncio

from sherlock.mcp_servers import github_server, loki_server, prometheus_server, tempo_server


async def _main() -> None:
    # In real deployment each server is its own MCP process; here we just keep
    # the asyncio loop alive so the in-process shim is reachable by clients.
    await asyncio.gather(
        loki_server.serve(),
        prometheus_server.serve(),
        tempo_server.serve(),
        github_server.serve(),
    )


def run() -> None:
    asyncio.run(_main())


if __name__ == "__main__":
    run()
