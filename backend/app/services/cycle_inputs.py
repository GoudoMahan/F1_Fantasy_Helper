import json
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.models import Event, Season, SourceSnapshot
from app.persistence.result_models import ResultSourceSnapshot
from app.seed.import_2026 import load_event_calendar
from app.services.forecasting import MODEL_SEED, MODEL_VERSION


def cycle_input_fingerprint(session: Session, season: int) -> str:
    fantasy = session.execute(
        select(
            SourceSnapshot.id,
            SourceSnapshot.content_hash,
            SourceSnapshot.snapshot_phase,
            SourceSnapshot.parse_status,
        )
        .join(Season, SourceSnapshot.season_id == Season.id)
        .where(Season.year == season)
        .order_by(SourceSnapshot.id)
    ).all()
    results = session.execute(
        select(ResultSourceSnapshot.id, ResultSourceSnapshot.content_hash)
        .join(Event, ResultSourceSnapshot.event_id == Event.id)
        .join(Season)
        .where(Season.year == season)
        .order_by(ResultSourceSnapshot.id)
    ).all()
    payload = {
        "season": season,
        "fantasy": [tuple(row) for row in fantasy],
        "results": [tuple(row) for row in results],
        "model": MODEL_VERSION,
        "seed": MODEL_SEED,
        "calendar": load_event_calendar().model_dump(mode="json"),
    }
    return sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
