import re
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from hashlib import sha256

import httpx
from bs4 import BeautifulSoup, Tag

from app.domain.enums import SessionStatus

RESULT_URL = "https://www.formula1.com/en/results/{season}/races/{meeting}/{slug}/{session}"


class ResultSession(StrEnum):
    QUALIFYING = "qualifying"
    SPRINT_QUALIFYING = "sprint-qualifying"
    SPRINT = "sprint-results"
    RACE = "race-result"
    SPRINT_GRID = "sprint-grid"
    STARTING_GRID = "starting-grid"


SESSION_ORDER = (
    ResultSession.QUALIFYING,
    ResultSession.SPRINT_QUALIFYING,
    ResultSession.SPRINT_GRID,
    ResultSession.SPRINT,
    ResultSession.STARTING_GRID,
    ResultSession.RACE,
)


@dataclass(frozen=True, kw_only=True)
class ResultContext:
    season: int
    round_number: int
    meeting_key: int
    event_name: str
    event_slug: str
    session: ResultSession

    @property
    def source_url(self) -> str:
        return RESULT_URL.format(
            season=self.season,
            meeting=self.meeting_key,
            slug=self.event_slug,
            session=self.session.value,
        )


@dataclass(frozen=True, kw_only=True)
class ResultRawSnapshot:
    text: str
    context: ResultContext
    fetched_at: datetime

    @classmethod
    def from_text(
        cls, text: str, context: ResultContext, fetched_at: datetime
    ) -> "ResultRawSnapshot":
        return cls(text=text, context=context, fetched_at=fetched_at)

    @property
    def content_hash(self) -> str:
        return sha256(self.text.encode("utf-8")).hexdigest()


@dataclass(frozen=True, kw_only=True)
class OfficialResultEntry:
    driver_number: int
    driver_name: str
    team_name: str
    finish_position: int | None
    status: SessionStatus


@dataclass(frozen=True, kw_only=True)
class OfficialResultBatch:
    raw: ResultRawSnapshot
    entries: tuple[OfficialResultEntry, ...]


@dataclass(frozen=True, kw_only=True)
class ResultValidationReport:
    is_complete: bool
    errors: tuple[str, ...]


class OfficialResultsAdapter:
    def fetch(self, context: ResultContext) -> ResultRawSnapshot:
        response = httpx.get(context.source_url, timeout=15.0, follow_redirects=False)
        response.raise_for_status()
        return ResultRawSnapshot.from_text(response.text, context, datetime.now(UTC))

    def parse(self, raw: ResultRawSnapshot) -> OfficialResultBatch:
        table = BeautifulSoup(raw.text, "html.parser").find("table")
        if not isinstance(table, Tag):
            raise ValueError("official result page does not contain a table")
        rows = table.find_all("tr")
        if len(rows) < 2:
            raise ValueError("official result table is empty")
        headers = [_header(cell.get_text(" ", strip=True)) for cell in rows[0].find_all("th")]
        entries = tuple(_parse_row(headers, row) for row in rows[1:])
        return OfficialResultBatch(raw=raw, entries=entries)

    def available_sessions(self, raw: ResultRawSnapshot) -> tuple[ResultSession, ...]:
        soup = BeautifulSoup(raw.text, "html.parser")
        slugs = {
            str(anchor.get("href", "")).rstrip("/").rsplit("/", 1)[-1]
            for anchor in soup.find_all("a")
        }
        return tuple(session for session in SESSION_ORDER if session.value in slugs)

    def validate(
        self,
        batch: OfficialResultBatch,
        expected_driver_count: int,
    ) -> ResultValidationReport:
        count = len(batch.entries)
        session = batch.raw.context.session
        requires_full_grid = session in (ResultSession.RACE, ResultSession.STARTING_GRID)
        errors: list[str] = []
        count_invalid = count == 0 or count > expected_driver_count
        if count_invalid or (requires_full_grid and count != expected_driver_count):
            errors.append(f"expected {expected_driver_count} drivers; got {count}")
        names = [entry.driver_name.casefold() for entry in batch.entries]
        if len(names) != len(set(names)):
            errors.append("duplicate result drivers")
        return ResultValidationReport(is_complete=not errors, errors=tuple(errors))


def _parse_row(headers: list[str], row: Tag) -> OfficialResultEntry:
    values = [cell.get_text(" ", strip=True) for cell in row.find_all("td")]
    if len(values) != len(headers):
        raise ValueError("official result row does not match table headers")
    cells = dict(zip(headers, values, strict=True))
    position_text = cells["pos"]
    return OfficialResultEntry(
        driver_number=int(cells["no"]),
        driver_name=re.sub(r"\s+[A-Z]{3}$", "", cells["driver"]).strip(),
        team_name=cells["team"],
        finish_position=_position(position_text),
        status=_status(position_text, cells.get("time_retired", "")),
    )


def _header(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.casefold()).strip("_")


def _position(value: str) -> int | None:
    return int(value) if value.isdigit() else None


def _status(position: str, result: str) -> SessionStatus:
    marker = f"{position} {result}".upper()
    if "DQ" in marker or "DSQ" in marker:
        return SessionStatus.DISQUALIFIED
    if position.upper() == "NC" or any(code in marker for code in ("DNF", "DNS", "DNQ")):
        return SessionStatus.NOT_CLASSIFIED
    return SessionStatus.CLASSIFIED
