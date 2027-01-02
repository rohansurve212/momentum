import logging

from fastapi import APIRouter, FastAPI
from starlette.middleware.sessions import SessionMiddleware

from app.api.auth import router as auth_router
from app.api.cookies import send_refreshed_cookie
from app.api.errors import register_error_handling
from app.api.health import router as health_router
from app.api.onboarding import router as onboarding_router
from app.api.plan import router as plan_router
from app.api.today import router as today_router
from app.config import settings

OAUTH_CALLBACK_PATH = "/api/auth/google/callback"
OAUTH_COOKIE_MAX_AGE = 600


class RedactOAuthCallback(logging.Filter):
    """Keeps the authorization code and `state` out of Uvicorn's access log."""

    def filter(self, record: logging.LogRecord) -> bool:
        # Uvicorn's arguments: client, method, path with query, HTTP version, status.
        args = record.args
        if isinstance(args, tuple) and len(args) == 5:
            path = str(args[2]).partition("?")[0]
            if path.rstrip("/") == OAUTH_CALLBACK_PATH:
                record.args = (*args[:2], path, *args[3:])
        return True


logging.getLogger("uvicorn.access").addFilter(RedactOAuthCallback())


def create_app() -> FastAPI:
    app = FastAPI(title="Momentum")
    # Holds the OAuth state between the login redirect and the callback, nothing else.
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.session_secret.get_secret_value(),
        session_cookie="momentum_oauth",
        max_age=OAUTH_COOKIE_MAX_AGE,
        same_site="lax",
        https_only=settings.app_env != "development",
    )
    register_error_handling(app)
    # Added after the error middlewares so it wraps them, and error responses get the cookie.
    app.middleware("http")(send_refreshed_cookie)

    api_router = APIRouter(prefix="/api")
    api_router.include_router(health_router)
    api_router.include_router(auth_router)
    api_router.include_router(onboarding_router)
    api_router.include_router(plan_router)
    api_router.include_router(today_router)
    app.include_router(api_router)

    return app


app = create_app()
