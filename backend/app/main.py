from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.auth import router as auth_router
from app.core.config import get_settings
from app.core.database import database_is_up, get_session
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.modules.assessments.router import router as apply_router
from app.modules.jobs.router import router as jobs_router


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unreachable"]


def create_app() -> FastAPI:
    configure_logging(get_settings().log_level)
    app = FastAPI(title="Hiring desk API", version="0.1.0")
    register_error_handlers(app)
    app.include_router(auth_router)
    app.include_router(jobs_router)
    app.include_router(apply_router)

    @app.get(
        "/health",
        response_model=HealthResponse,
        responses={503: {"model": HealthResponse}},
        tags=["health"],
    )
    def health(
        response: Response, session: Annotated[Session, Depends(get_session)]
    ) -> HealthResponse:
        if database_is_up(session):
            return HealthResponse(status="ok", database="ok")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthResponse(status="degraded", database="unreachable")

    return app


app = create_app()
