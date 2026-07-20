from typing import Literal

from fastapi import FastAPI, status
from pydantic import BaseModel, ConfigDict

from app.config import settings


class HealthResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: Literal["ok"]


def create_app() -> FastAPI:
    application = FastAPI(title=settings.app_name)

    @application.get(
        "/api/health",
        response_model=HealthResponse,
        status_code=status.HTTP_200_OK,
    )
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    return application


app = create_app()
