"""The Google OpenID Connect client. Authlib does all token validation."""

from authlib.integrations.starlette_client import OAuth

from app.config import settings

GOOGLE_METADATA_URL = "https://accounts.google.com/.well-known/openid-configuration"

google = OAuth().register(
    name="google",
    server_metadata_url=GOOGLE_METADATA_URL,
    client_id=settings.google_client_id,
    client_secret=settings.google_client_secret.get_secret_value(),
    client_kwargs={"scope": "openid email profile", "code_challenge_method": "S256"},
)
