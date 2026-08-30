from collections.abc import Callable, Iterator
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi import Path as PathParam
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session, sessionmaker

from app.api.ingestion_schemas import (
    DataCoverageStatusSchema,
    OfficialRoundRefreshSchema,
    data_status_schema,
    official_refresh_schema,
)
from app.services.data_status import DataStatusService
from app.services.ingestion import IngestionResult, IngestionService, IngestionStatus
from app.services.official_round_refresh import (
    OfficialRefreshAdapters,
    OfficialRoundRefreshService,
)
from app.sources.base import SourceAdapter, SourceContext
from app.sources.fantasy_public import FantasyPublicAdapter
from app.sources.manual_json import ManualJsonAdapter
from app.sources.official_results import OfficialResultsAdapter


class SourceKind(StrEnum):
    FANTASY_PUBLIC = "fantasy_public"
    MANUAL_JSON = "manual_json"


class RefreshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: SourceKind
    season: int = Field(ge=2023, le=2100)
    round_number: int = Field(ge=1, le=30)
    event_name: str = Field(min_length=1, max_length=120)
    filename: str | None = Field(default=None, min_length=1, max_length=240)

    @model_validator(mode="after")
    def require_manual_filename(self) -> "RefreshRequest":
        if self.source is SourceKind.MANUAL_JSON and self.filename is None:
            raise ValueError("filename is required for manual_json")
        return self


class RefreshResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: IngestionStatus
    snapshot_id: int | None
    record_count: int
    errors: tuple[str, ...]


def build_ingestion_router(
    session_factory: sessionmaker[Session],
    import_root: Path,
    clock: Callable[[], datetime],
) -> APIRouter:
    router = APIRouter(prefix="/api/ingestion", tags=["ingestion"])

    def get_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    @router.post(
        "/refresh",
        response_model=RefreshResponse,
        status_code=status.HTTP_200_OK,
    )
    def refresh(
        request: RefreshRequest,
        session: Annotated[Session, Depends(get_session)],
    ) -> RefreshResponse:
        adapter = _adapter_for(request, import_root)
        context = SourceContext(
            season=request.season,
            round_number=request.round_number,
            event_name=request.event_name,
        )
        result = IngestionService(session).refresh(adapter, context)
        return _to_response(result)

    @router.get(
        "/status",
        response_model=DataCoverageStatusSchema,
        status_code=status.HTTP_200_OK,
    )
    def data_status(
        session: Annotated[Session, Depends(get_session)],
    ) -> DataCoverageStatusSchema:
        return data_status_schema(DataStatusService(session, clock).status())

    @router.post(
        "/official/{round_number}",
        response_model=OfficialRoundRefreshSchema,
        status_code=status.HTTP_200_OK,
    )
    def refresh_official_round(
        round_number: Annotated[int, PathParam(ge=1, le=23)],
        session: Annotated[Session, Depends(get_session)],
    ) -> OfficialRoundRefreshSchema:
        adapters = OfficialRefreshAdapters(
            fantasy=FantasyPublicAdapter(),
            results=OfficialResultsAdapter(),
        )
        try:
            result = OfficialRoundRefreshService(session, clock, adapters).refresh(round_number)
        except ValueError as error:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
        return official_refresh_schema(result)

    return router


def _adapter_for(request: RefreshRequest, import_root: Path) -> SourceAdapter:
    if request.source is SourceKind.FANTASY_PUBLIC:
        return FantasyPublicAdapter()
    return ManualJsonAdapter(import_root=import_root, filename=request.filename or "")


def _to_response(result: IngestionResult) -> RefreshResponse:
    return RefreshResponse(
        status=result.status,
        snapshot_id=result.snapshot_id,
        record_count=result.record_count,
        errors=result.errors,
    )
