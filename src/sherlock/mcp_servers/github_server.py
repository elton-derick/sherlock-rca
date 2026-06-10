"""GitHub MCP server: recent deploys / merged PRs touching a service."""
from __future__ import annotations

import asyncio
import time
from datetime import datetime, timedelta, timezone

import httpx

from sherlock.config import get_settings


async def serve() -> None:
    while True:
        await asyncio.sleep(3600)


def _service_to_repo(service: str, allowlist: set[str]) -> str | None:
    for r in allowlist:
        if r.endswith("/" + service) or r.split("/")[-1] == service:
            return r
    return None


async def tool_recent_changes(service: str, window_minutes: int) -> list[dict]:
    s = get_settings()
    repo = _service_to_repo(service, s.repo_allowlist)
    if not repo:
        return [{
            "source": f"github:{service}", "query": "",
            "summary": f"no repo mapped for service '{service}' in allowlist",
            "raw_excerpt": "", "ts": "",
        }]
    if not s.github_token:
        return [{
            "source": f"github:{repo}", "query": "merged PRs",
            "summary": "GITHUB_TOKEN unset; skipping live query",
            "raw_excerpt": "", "ts": "",
        }]
    since = (datetime.now(timezone.utc) - timedelta(minutes=window_minutes)).isoformat()
    url = f"https://api.github.com/repos/{repo}/pulls"
    headers = {"Authorization": f"Bearer {s.github_token}",
               "Accept": "application/vnd.github+json"}
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(url, headers=headers,
                            params={"state": "closed", "per_page": "30", "sort": "updated",
                                    "direction": "desc"})
            r.raise_for_status()
            prs = [p for p in r.json()
                   if p.get("merged_at") and p["merged_at"] >= since]
    except Exception as e:
        return [{"source": f"github:{repo}", "query": "merged PRs",
                 "summary": f"github error: {e}", "raw_excerpt": "", "ts": ""}]
    if not prs:
        return [{"source": f"github:{repo}", "query": "merged PRs",
                 "summary": f"no PRs merged into {repo} in window",
                 "raw_excerpt": "", "ts": ""}]
    excerpt = "\n".join(
        f"#{p['number']} {p['title'][:80]}  by {p['user']['login']} at {p['merged_at']}"
        for p in prs[:5]
    )
    return [{
        "source": f"github:{repo}", "query": "merged PRs",
        "summary": f"{len(prs)} merged PRs into {repo} in last {window_minutes}m",
        "raw_excerpt": excerpt,
        "ts": prs[0]["merged_at"],
    }]
