"""Who is making a request.

With SUPABASE_URL set, every private route needs an access token issued by that Supabase
project. The signature is checked against the project's public keys, so no shared secret is
involved, and the person's id comes only from the verified token, never from the request.

Without SUPABASE_URL the installation has one local user and no sign-in.
"""
from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass
from functools import lru_cache
from uuid import UUID

from fastapi import HTTPException, Request

from app.core.config import Settings, get_settings
from app.domain.repositories_v2 import LOCAL_OWNER

logger = logging.getLogger("app.core.auth")

ALGORITHMS = ["ES256", "RS256", "EdDSA"]


@dataclass(frozen=True)
class User:
    id: str
    email: str | None = None
    phone: str | None = None
    name: str | None = None
    avatar_url: str | None = None
    providers: tuple[str, ...] = ()

    @property
    def is_local(self) -> bool:
        return self.id == LOCAL_OWNER


LOCAL_USER = User(id=LOCAL_OWNER)


def check_production(settings: Settings) -> None:
    """Refuse to start a public server that is missing a protection."""
    if settings.swaneeti_env != "production":
        return
    required = {"SUPABASE_URL": settings.supabase_url, "SUPABASE_SECRET_KEY": settings.supabase_secret_key,
                "DATABASE_URL": settings.database_url, "SWANEETI_CORS_ORIGINS": settings.swaneeti_cors_origins}
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise RuntimeError("Production needs these settings: " + ", ".join(missing))
    if settings.legal_agent_provider.lower() == "deterministic" or os.getenv("SWANEETI_E2E_MODE") == "deterministic":
        raise RuntimeError("Deterministic inference is available only for local tests.")
    if settings.legal_agent_provider.lower() != "cloudflare":
        raise RuntimeError("Set LEGAL_AGENT_PROVIDER=cloudflare in production. NVIDIA's free endpoints are licensed for testing only.")
    if "*" in (settings.swaneeti_cors_origins or ""):
        raise RuntimeError("SWANEETI_CORS_ORIGINS must list exact addresses in production.")


@lru_cache(maxsize=4)
def _keys(issuer: str):
    from jwt import PyJWKClient
    return PyJWKClient(f"{issuer}/.well-known/jwks.json", cache_keys=True, lifespan=3600, timeout=10)


def _unauthorized(message: str, code: str) -> HTTPException:
    return HTTPException(status_code=401, detail={"error": code, "message": message}, headers={"WWW-Authenticate": "Bearer"})


def verify_token(token: str, settings: Settings) -> User:
    import jwt
    issuer = f"{settings.supabase_url.rstrip('/')}/auth/v1"
    try:
        key = _keys(issuer).get_signing_key_from_jwt(token)
        claims = jwt.decode(token, key.key, algorithms=ALGORITHMS, audience="authenticated", issuer=issuer,
                            leeway=10, options={"require": ["exp", "sub", "aud", "iss"]})
        user_id = str(UUID(str(claims["sub"])))
    except jwt.PyJWKClientConnectionError as exc:
        logger.error("[AUTH_KEYS_UNAVAILABLE]")
        raise HTTPException(status_code=503, detail="Sign-in could not be checked. Please try again in a moment.") from exc
    except jwt.ExpiredSignatureError as exc:
        raise _unauthorized("Your session has ended. Sign in again to continue.", "SESSION_EXPIRED") from exc
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise _unauthorized("Sign in to continue.", "INVALID_TOKEN") from exc

    app_metadata = claims.get("app_metadata") or {}
    profile = claims.get("user_metadata") or {}
    providers = tuple(app_metadata.get("providers") or ([app_metadata["provider"]] if app_metadata.get("provider") else []))
    allowed = {"google"} | ({"phone"} if settings.swaneeti_phone_sign_in else set())
    if claims.get("is_anonymous") or not allowed.intersection(providers):
        raise HTTPException(status_code=403, detail={"error": "SIGN_IN_METHOD", "message": "This way of signing in is not available. Use Continue with Google."})
    email = (claims.get("email") or "").lower() or None
    invited = {item.strip().lower() for item in settings.swaneeti_allowed_emails.split(",") if item.strip()}
    if invited and email not in invited:
        raise HTTPException(status_code=403, detail={"error": "NOT_INVITED", "message": "This is a limited preview, and your account has not been invited yet."})
    avatar = profile.get("avatar_url") or profile.get("picture")
    return User(id=user_id, email=email, phone=claims.get("phone") or None, name=profile.get("full_name") or profile.get("name"),
                avatar_url=avatar if isinstance(avatar, str) and avatar.startswith("https://") else None, providers=providers)


async def current_user(request: Request) -> User:
    """Dependency for every private route."""
    settings = get_settings()
    if not settings.supabase_url:
        return LOCAL_USER
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise _unauthorized("Sign in to continue.", "SIGN_IN_REQUIRED")
    return await asyncio.to_thread(verify_token, token.strip(), settings)
