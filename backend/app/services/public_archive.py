"""Pinned public Fantasy data. See docs/data/2026-replay.md for provenance and licence."""
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

ARCHIVE_PATH = Path(__file__).resolve().parents[1] / "seed" / "2026_public_archive.json"


@dataclass(frozen=True)
class ArchiveValue:
    points: int
    price: int
    published: datetime


@lru_cache(maxsize=1)
def _read(raw: bytes) -> dict[int, dict[str, ArchiveValue]]:
    rounds = {}
    for record in json.loads(raw):
        number = record["round"]
        published = max(
            datetime.fromisoformat(record["published"]),
            datetime.fromisoformat(record["generated"]).replace(tzinfo=UTC),
        )
        if number in rounds or len(record["assets"]) != 33:
            raise ValueError("Invalid archive round")
        rounds[number] = {
            name: ArchiveValue(points, price, published)
            for name, (points, price) in record["assets"].items()
        }
    return rounds


def archive_history(lock: datetime, target: int) -> dict[int, dict[str, ArchiveValue]]:
    return {
        n: assets for n, assets in _read(ARCHIVE_PATH.read_bytes()).items()
        if n < target and next(iter(assets.values())).published < lock
    }
