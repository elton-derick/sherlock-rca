"""Fire a synthetic alert at a running Sherlock API."""
from __future__ import annotations

import json
import os
import sys
import urllib.request

URL = os.environ.get("SHERLOCK_URL", "http://localhost:8090") + "/investigate"

PAYLOAD = {
    "alert": {
        "source": "demo",
        "labels": {"service": "checkout-api", "severity": "critical"},
        "annotations": {"summary": "5xx rate on checkout-api > 5% for 3m"},
    }
}


def main() -> int:
    req = urllib.request.Request(
        URL, data=json.dumps(PAYLOAD).encode(),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        body = json.loads(r.read())
    print(body.get("postmortem_md", "")[:4000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
