from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.health import router as health_router


def create_app() -> FastAPI:
    app = FastAPI(title="Momentum")

    @app.exception_handler(SQLAlchemyError)
    def handle_database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"status": "error", "db": "error"})

    api_router = APIRouter(prefix="/api")
    api_router.include_router(health_router)
    app.include_router(api_router)

    return app


app = create_app()
