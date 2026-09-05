from dataclasses import replace
from pathlib import Path

from app.persistence.repositories import SnapshotRepository
from app.seed.load_seed import parse_seed
from app.services.cycle_inputs import cycle_input_fingerprint


def test_cycle_fingerprint_tracks_saved_inputs_not_run_identity(session):
    seed = parse_seed(Path(__file__).parents[2] / "app/seed/2026_round_11.json")
    repository = SnapshotRepository(session)
    repository.save_validated(seed)
    first = cycle_input_fingerprint(session, 2026)
    repository.save_validated(seed)
    assert cycle_input_fingerprint(session, 2026) == first

    repository.save_validated(replace(seed, raw_content="corrected input"))

    assert cycle_input_fingerprint(session, 2026) != first
