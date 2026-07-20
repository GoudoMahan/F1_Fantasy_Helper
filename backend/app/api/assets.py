from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, sessionmaker

from app.api.schemas import (
    AssetCollectionSchema,
    AssetDetailSchema,
    collection_schema,
    detail_schema,
)
from app.domain.assets import AssetKind
from app.services.assets import AssetQueryService


def build_assets_router(
    session_factory: sessionmaker[Session],
    clock: Callable[[], datetime],
) -> APIRouter:
    router = APIRouter(prefix="/api/assets", tags=["assets"])

    def get_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    @router.get("", response_model=AssetCollectionSchema, status_code=status.HTTP_200_OK)
    def list_assets(
        session: Annotated[Session, Depends(get_session)],
        season: Annotated[int, Query(ge=2023, le=2100)] = 2026,
        kind: AssetKind | None = None,
    ) -> AssetCollectionSchema:
        collection = AssetQueryService(session, clock).list_latest(season, kind)
        return collection_schema(collection)

    @router.get("/{asset_id}", response_model=AssetDetailSchema, status_code=status.HTTP_200_OK)
    def asset_detail(
        asset_id: int,
        session: Annotated[Session, Depends(get_session)],
    ) -> AssetDetailSchema:
        detail = AssetQueryService(session, clock).detail(asset_id)
        if detail is None:
            raise HTTPException(status_code=404, detail="Asset not found")
        return detail_schema(detail)

    return router
