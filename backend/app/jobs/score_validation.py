"""Reproduce the 2026 retrospective score comparison, not a live backtest."""

import csv
import sqlite3
import unicodedata
from collections import defaultdict
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from statistics import fmean

from app.domain.assets import AssetKind
from app.forecasting.baseline import forecast_asset
from app.forecasting.models import ForecastInput, ForecastStrategy
from app.seed.import_2026 import load_event_calendar


def match_results(drivers, rows):
    def key(name):
        return unicodedata.normalize("NFC", " ".join(name.split())).casefold()

    names = {key(name): i for i, name in drivers.items()}
    if not all(names) or len(names) != len(drivers):
        raise ValueError("ambiguous CSV driver names")
    identities = {}
    results = {}
    for number, local_id, name, status in rows:
        identifier = names.get(key(name))
        if identifier is None:
            continue
        previous = identities.setdefault(identifier, local_id)
        if previous != local_id or (number, identifier) in results:
            raise ValueError(f"ambiguous driver: {name!a}")
        results[number, identifier] = status
    if missing := drivers.keys() - identities.keys():
        raise ValueError(f"unmatched CSV driver IDs: {sorted(missing)}")
    return results


def predict(identifier, kind, scores, statuses, formats, target):
    history = sorted(n for n in scores if n < target)

    def model(numbers):
        asset = ForecastInput(
            asset_id=identifier, name=str(identifier), kind=AssetKind(kind),
            price_tenths=0, round_scores=tuple(scores[n] for n in numbers),
            price_changes_tenths=(),
        )
        return forecast_asset(asset, ForecastStrategy.BALANCED, 42)

    base = model(history)
    same = [n for n in history if formats[n] == formats[target]]
    forecasts = {"all": base, "format": model(same) if len(same) >= 3 else base}
    if kind == "driver":
        good, bad = [], []
        for number in history:
            status = statuses.get((number, identifier))
            if status not in {"classified", "not_classified"}:
                raise ValueError(f"missing or unsupported status: R{number}, driver {identifier}")
            (good if status == "classified" else bad).append(number)
        forecasts["finish"] = base
        if good and bad:
            combined = model(good).expected * len(good) + sum(scores[n] for n in bad)
            expected = combined / len(history)
            shift = expected - base.expected
            forecasts["finish"] = replace(
                base, expected=expected, p10=base.p10 + shift, p90=base.p90 + shift
            )
    return forecasts


def main():
    root = Path(__file__).resolve().parents[2]
    calendar = load_event_calendar()
    formats = {e.round_number: e.lock_session for e in calendar.events}
    assets, scores = {}, defaultdict(dict)
    with (root.parent / "docs/research/2026/rounds.csv").open(encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            i, n = int(row["asset_id"]), int(row["round"])
            identity = row["kind"], row["name"]
            if assets.setdefault(i, identity) != identity or n in scores[i]:
                raise ValueError(f"conflicting CSV identity or duplicate R{n}, asset {i}")
            scores[i][n] = int(row["points"])
    drivers = {i: name for i, (kind, name) in assets.items() if kind == "driver"}
    uri = (root / "data/verify-season-0010.db").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        rows = db.execute("""
            SELECT e.round_number, a.id, a.name, r.status
            FROM session_results r JOIN events e ON e.id = r.event_id
            JOIN seasons s ON s.id = e.season_id
            JOIN assets a ON a.id = r.asset_id AND a.season_id = s.id
            WHERE s.year = ? AND a.kind = 'driver' AND r.session_type = 'race'
        """, (calendar.season,))
        statuses = match_results(drivers, rows)

    stats = defaultdict(list)
    for target in range(1, 24):
        if sum(target in history for history in scores.values()) != 33:
            raise ValueError(f"incomplete CSV round: R{target}")
        if target < 15:
            continue
        for i, history in scores.items():
            if target not in history or target - 1 not in history or sum(
                n < target for n in history
            ) < 3:
                continue
            kind = assets[i][0]
            actual = history[target]
            for key, p in predict(i, kind, history, statuses, formats, target).items():
                stats[kind, key].append((
                    p.expected - actual, p.p10 <= actual <= p.p90, p.p90 - p.p10
                ))
    for (kind, key), observations in sorted(stats.items()):
        errors, hits, widths = zip(*observations, strict=True)
        print(kind, key, len(errors), f"MAE={fmean(map(abs, errors)):.3f}",
              f"bias={fmean(errors):+.3f} coverage={fmean(hits):.1%} width={fmean(widths):.3f}")


if __name__ == "__main__":
    main()
