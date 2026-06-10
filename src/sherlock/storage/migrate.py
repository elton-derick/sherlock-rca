"""Schema bootstrap. Idempotent; safe to re-run."""
from __future__ import annotations

from sherlock.storage.db import Base, engine


def main() -> None:
    Base.metadata.create_all(engine())
    print("ok")


if __name__ == "__main__":
    main()
