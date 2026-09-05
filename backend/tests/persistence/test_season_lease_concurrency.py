from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.persistence.models import Season
from app.persistence.season_run_repositories import SeasonLeaseRepository


def test_simultaneous_workers_have_exactly_one_lease_winner(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'concurrent.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine)
    with factory() as session:
        session.add(Season(year=2026))
        session.commit()
    barrier = Barrier(2)
    now = datetime(2026, 9, 5, tzinfo=UTC)

    def acquire(owner):
        with factory() as session:
            barrier.wait(timeout=5)
            return SeasonLeaseRepository(session).acquire(2026, owner, now, timedelta(minutes=10))

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(acquire, ("worker-a", "worker-b")))

    assert sorted(results) == [False, True]
    engine.dispose()
