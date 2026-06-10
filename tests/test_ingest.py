from sherlock.memory.ingest import parse_postmortem


SAMPLE = """# INC-0042: checkout-api 500 spike

## Summary
Image bump in checkout-api caused an OOMKill loop for ~12 minutes.

## Affected services
- checkout-api
- cart-bff

## Root cause
Memory request unchanged while the new jvm baseline grew 280MB.

## Resolution
Reverted PR #4421.
"""


def test_parse_postmortem_extracts_fields():
    rec = parse_postmortem(SAMPLE, fallback_id="x")
    assert "INC" in rec.id.upper()
    assert "OOM" in rec.summary or "image" in rec.summary.lower()
    assert "checkout-api" in rec.services
    assert "memory" in rec.cause.lower() or "jvm" in rec.cause.lower()
