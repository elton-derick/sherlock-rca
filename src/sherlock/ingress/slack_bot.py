"""Optional Slack bot front-end. Imports slack_bolt lazily."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from sherlock.config import get_settings
from sherlock.orchestrator.graph import graph

log = logging.getLogger(__name__)


def build_app():
    from slack_bolt.async_app import AsyncApp  # type: ignore
    s = get_settings()
    app = AsyncApp(token=s.slack_bot_token, signing_secret=s.slack_signing_secret)

    @app.command("/sherlock")
    async def on_cmd(ack, body, respond) -> None:  # type: ignore[no-untyped-def]
        await ack()
        text = (body.get("text") or "").strip() or "investigate the latest sev2 alert"
        alert: dict[str, Any] = {"source": "slack", "summary": text,
                                 "labels": {"service": "unknown"}}
        final = await graph.ainvoke({"incident_id": "INC-SLACK",
                                     "alert": alert})
        await respond(text=final.get("postmortem_md", "(no result)")[:2900])

    return app


def run() -> None:
    from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler  # type: ignore
    s = get_settings()
    app = build_app()
    handler = AsyncSocketModeHandler(app, s.slack_bot_token)
    asyncio.run(handler.start_async())
