"""Fake sign-in settings, set before any test imports the app.

Environment variables win over `.env`, so tests never use real Google credentials.
"""

import os

os.environ.update(
    {
        "GOOGLE_CLIENT_ID": "test-client-id",
        "GOOGLE_CLIENT_SECRET": "test-client-secret",
        "GOOGLE_REDIRECT_URI": "http://localhost:5173/api/auth/google/callback",
        "SESSION_SECRET": "test-only-not-a-secret-000000000000",
        "ALLOWED_EMAILS": "",
        "FRONTEND_URL": "http://localhost:5173",
    }
)
