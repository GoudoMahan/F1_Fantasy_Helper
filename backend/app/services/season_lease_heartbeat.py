from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from threading import Event, Thread

from sqlalchemy import event, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.persistence.models import Season
from app.persistence.season_run_models import SeasonLeaseRecord
from app.services.season_cycle_policy import SeasonCycleConflict


class LeaseLostError(SeasonCycleConflict):
    """Raised before a stale worker can commit business data."""


@dataclass(frozen=True, kw_only=True)
class LeaseIdentity:
    season: int
    owner_id: str
    duration: timedelta


class LeaseHeartbeat:
    def __init__(
        self,
        session: Session,
        identity: LeaseIdentity,
        clock: Callable[[], datetime],
    ) -> None:
        self._session = session
        self._identity = identity
        self._clock = clock
        self._factory = sessionmaker(bind=session.get_bind(), expire_on_commit=False)
        self._stopped, self._lost = Event(), False
        self._thread: Thread | None = None

    def start(self) -> None:
        event.listen(self._session, "before_commit", self._fence)

    def __enter__(self):
        self.start()
        self.start_background()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()
        if exc[0] is not None:
            self._session.rollback()

    def start_background(self) -> None:
        self._thread = Thread(target=self._beat, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        event.remove(self._session, "before_commit", self._fence)
        self._stopped.set()
        if self._thread is not None:
            self._thread.join(timeout=1)

    def renew(self) -> bool:
        if self._lost:
            return False
        with self._factory() as isolated:
            renewed = isolated.execute(self._renewal()).rowcount == 1
            isolated.commit()
        self._lost = not renewed
        return renewed

    def ensure_owned(self) -> None:
        # Conditional write and business commit share a transaction: another owner
        # cannot acquire the lease between this check and the protected commit.
        if self._lost or self._session.execute(self._renewal()).rowcount != 1:
            self._lost = True
            raise LeaseLostError("season lease was lost")

    def _fence(self, _session: Session) -> None:
        self.ensure_owned()

    def _renewal(self):
        now = self._clock()
        return (
            update(SeasonLeaseRecord)
            .where(
                SeasonLeaseRecord.season_id
                == select(Season.id).where(Season.year == self._identity.season).scalar_subquery(),
                SeasonLeaseRecord.owner_id == self._identity.owner_id,
                SeasonLeaseRecord.expires_at > now,
            )
            .values(expires_at=now + self._identity.duration)
            .execution_options(synchronize_session=False)
        )

    def _beat(self) -> None:
        seconds = max(1.0, self._identity.duration.total_seconds() / 3)
        while not self._stopped.wait(seconds):
            try:
                if not self.renew():
                    return
            except Exception:
                self._lost = True
                return
