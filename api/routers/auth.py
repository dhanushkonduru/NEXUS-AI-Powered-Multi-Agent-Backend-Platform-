"""
NEXUS Auth Router — Registration, login, and API key management.

Endpoints:
  POST /api/auth/register   — Create user + generate API key
  POST /api/auth/login      — Verify password, return JWT
  POST /api/auth/rotate-key — Generate new API key, invalidate old
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timezone, timedelta
from uuid import uuid4

import structlog
from fastapi import APIRouter, HTTPException, Request, status
from jose import jwt
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr
from sqlalchemy import select

from api.dependencies import DbSessionDep
from api.models.user import User
from core.config import get_settings
from core.redis_client import get_redis

logger = structlog.get_logger(__name__)
settings = get_settings()

router = APIRouter(prefix="/api/auth", tags=["auth"])

# ── Password Hashing ────────────────────────────────────────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _generate_api_key() -> str:
    """Generate a secure random API key with 'nxs_' prefix."""
    return f"nxs_{secrets.token_urlsafe(48)}"


def _hash_api_key(api_key: str) -> str:
    """SHA-256 hash of an API key for storage."""
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


def _create_access_token(user_id: str, email: str) -> str:
    """Create a JWT access token with 24hr expiry."""
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload = {
        "sub": user_id,
        "email": email,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "access",
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


# ── Schemas ──────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    display_name: str | None = None


class RegisterResponse(BaseModel):
    user_id: str
    email: str
    api_key: str  # Shown ONCE, never again


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: str
    email: str


class RotateKeyResponse(BaseModel):
    new_api_key: str  # Shown ONCE, never again
    message: str


# ── Endpoints ────────────────────────────────────────────────────

@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
async def register(payload: RegisterRequest, db: DbSessionDep):
    """Create a new user account.

    Returns the API key — this is shown ONCE and cannot be retrieved later.
    Store it securely.
    """
    # Check if email already exists
    existing = await db.execute(
        select(User).where(User.email == payload.email)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    # Validate password
    if len(payload.password) < 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Password must be at least 8 characters.",
        )

    # Generate credentials
    api_key = _generate_api_key()
    hashed_key = _hash_api_key(api_key)
    hashed_password = pwd_context.hash(payload.password)

    user = User(
        id=uuid4(),
        email=payload.email,
        display_name=payload.display_name,
        hashed_password=hashed_password,
        hashed_api_key=hashed_key,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)

    logger.info("user_registered", user_id=str(user.id), email=user.email)

    return RegisterResponse(
        user_id=str(user.id),
        email=user.email,
        api_key=api_key,
    )


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="Login with email and password",
)
async def login(payload: LoginRequest, db: DbSessionDep):
    """Authenticate with email + password, receive a JWT access token.

    Token is valid for 24 hours.
    """
    result = await db.execute(
        select(User).where(User.email == payload.email)
    )
    user = result.scalar_one_or_none()

    if not user or not user.hashed_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not pwd_context.verify(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )

    access_token = _create_access_token(str(user.id), user.email)

    logger.info("user_login", user_id=str(user.id), email=user.email)

    return LoginResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user_id=str(user.id),
        email=user.email,
    )


@router.post(
    "/rotate-key",
    response_model=RotateKeyResponse,
    summary="Rotate API key",
)
async def rotate_key(request: Request, db: DbSessionDep):
    """Generate a new API key and invalidate the old one.

    Requires a valid API key or JWT in the request header.
    Returns the new API key — shown ONCE.
    """
    user_data = getattr(request.state, "user", None)
    if not user_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to rotate key.",
        )

    user_id = user_data.get("id")
    result = await db.execute(
        select(User).where(User.id == user_id)
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    # ── Invalidate old key in Redis cache ─────────────────────
    old_cache_key = f"nexus:auth:apikey:{user.hashed_api_key}"
    try:
        redis = await get_redis()
        await redis.delete(old_cache_key)
    except Exception:
        pass

    # ── Generate new key ──────────────────────────────────────
    new_api_key = _generate_api_key()
    user.hashed_api_key = _hash_api_key(new_api_key)
    await db.flush()

    logger.info("api_key_rotated", user_id=str(user.id), email=user.email)

    return RotateKeyResponse(
        new_api_key=new_api_key,
        message="API key rotated successfully. Store the new key securely — it cannot be retrieved later.",
    )
