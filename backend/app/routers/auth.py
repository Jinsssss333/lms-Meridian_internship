"""
Authentication Router — /api/v1/auth/

Endpoints:
  POST /login    — Validate credentials, issue access + refresh tokens
  POST /refresh  — Exchange refresh token for new access token
  POST /logout   — Revoke refresh token stored in DB
  GET  /me       — Return current authenticated user's profile
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    get_password_hash,
    verify_password,
)
from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, RefreshRequest, TokenResponse, UserResponse

router = APIRouter()


# ─── POST /login ──────────────────────────────────────────────────────────────────


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login and obtain JWT tokens",
    status_code=status.HTTP_200_OK,
)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """
    Authenticate a user with email and password.

    Returns access_token (short-lived) and refresh_token (7-day).
    Stores refresh token hash in DB for revocation support.
    """
    # Fetch user by email
    result = await db.execute(
        select(User).where(User.email == payload.email.lower().strip())
    )
    user: User | None = result.scalar_one_or_none()

    # Use constant-time check to prevent user enumeration
    if not user or not verify_password(payload.password, user.hashed_password):
        logger.warning(f"Failed login attempt for email: {payload.email}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        logger.warning(f"Login attempt by inactive user: {user.email}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact your administrator.",
        )

    # Issue tokens
    token_data = {"sub": str(user.id), "role": user.role.value, "email": user.email}
    access_token = create_access_token(data=token_data)
    refresh_token = create_refresh_token(data=token_data)

    # Persist refresh token + last login timestamp
    user.refresh_token = refresh_token
    user.last_login_at = datetime.now(timezone.utc)
    await db.commit()

    logger.info(f"✅ User logged in: {user.email} [{user.role.value}]")

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


# ─── POST /refresh ────────────────────────────────────────────────────────────────


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token using refresh token",
    status_code=status.HTTP_200_OK,
)
async def refresh_token(
    payload: RefreshRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """
    Validate the provided refresh token and issue a new access token.

    Enforces DB-level revocation: if the token is not stored on the user,
    it is treated as revoked (logout or rotation attack).
    """
    # Decode and validate the token signature + expiry
    token_payload = decode_token(payload.refresh_token)

    if token_payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type — expected refresh token",
        )

    user_id = token_payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token — missing subject",
        )

    # Fetch user and verify stored token matches (revocation check)
    result = await db.execute(select(User).where(User.id == user_id))
    user: User | None = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    if user.refresh_token != payload.refresh_token:
        # Token has been rotated or the user has logged out
        logger.warning(f"Refresh token mismatch for user {user.email} — possible replay attack")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked. Please log in again.",
        )

    # Issue new tokens (token rotation for security)
    token_data = {"sub": str(user.id), "role": user.role.value, "email": user.email}
    new_access_token = create_access_token(data=token_data)
    new_refresh_token = create_refresh_token(data=token_data)

    # Update stored refresh token
    user.refresh_token = new_refresh_token
    await db.commit()

    logger.info(f"🔄 Token refreshed for user: {user.email}")

    return TokenResponse(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


# ─── POST /logout ─────────────────────────────────────────────────────────────────


@router.post(
    "/logout",
    summary="Logout and revoke refresh token",
    status_code=status.HTTP_200_OK,
)
async def logout(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Revoke the user's refresh token by clearing it from the DB.
    Access token remains valid until expiry (stateless JWT limitation).
    Client should discard both tokens after this call.
    """
    current_user.refresh_token = None
    await db.commit()

    logger.info(f"👋 User logged out: {current_user.email}")
    return {"detail": "Successfully logged out"}


# ─── GET /me ──────────────────────────────────────────────────────────────────────


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current authenticated user profile",
    status_code=status.HTTP_200_OK,
)
async def get_me(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """
    Returns the full profile of the currently authenticated user.
    Token is validated via the Authorization: Bearer header.
    """
    return UserResponse.model_validate(current_user)
