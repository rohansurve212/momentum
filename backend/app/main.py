from fastapi import APIRouter, FastAPI

from app.api.auth import router as auth_router
from app.api.errors import register_error_handling
from app.api.health import router as health_router


def create_app() -> FastAPI:
    app = FastAPI(title="Momentum")
    register_error_handling(app)

    api_router = APIRouter(prefix="/api")
    api_router.include_router(health_router)
    api_router.include_router(auth_router)
    app.include_router(api_router)

    return app


app = create_app()
