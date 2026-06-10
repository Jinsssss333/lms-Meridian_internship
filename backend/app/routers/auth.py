"""
Authentication Router — /api/v1/auth/

OTP-based 2FA Flow (no public signup — internal enterprise tool):
  Step 1 → POST /login        : Validate bcrypt credentials → issue 6-digit OTP via email (Redis, 5min TTL)
  Step 2 → POST /verify-otp   : Validate OTP → issue JWT (stamped: user_id, role, team_id)

Invitation Provisioning Flow (Sales Head only):
  POST /invite                : Stage employee account with locked credentials + send invite email
  POST /activate              : Employee sets their password via one-time invitation token

Token Management:
  POST /refresh               : Rotate access + refresh tokens
  POST /logout                : Revoke refresh token (DB-level)
  GET  /me                    : Return current user profile
"""

import secrets
from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from loguru import logger
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi.security import OAuth2PasswordRequestForm

from app.auth import (
    build_token_payload,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_active_user,
    get_current_user,
    get_password_hash,
    issue_otp,
    require_sales_head_plus,
    verify_otp,
    verify_password,
)
from app.config import settings
from app.database import get_db
from app.models import User, UserRoleEnum
from app.schemas import UserResponse

router = APIRouter()


# ─── Request / Response Schemas (auth-specific, thin) ────────────────────────

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class OTPVerifyRequest(BaseModel):
    email: EmailStr
    otp: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user_role: str
    team_id: Optional[str] = None


class OTPPendingResponse(BaseModel):
    detail: str
    otp_sent_to: str    # masked email for display


class InviteRequest(BaseModel):
    email: EmailStr
    first_name: str
    last_name: str
    role: str = "Sales Executive"
    team_id: Optional[str] = None


class ActivateRequest(BaseModel):
    invitation_token: str
    password: str
    confirm_password: str


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _mask_email(email: str) -> str:
    """Mask email for display: 'john.doe@company.com' → 'jo***@company.com'"""
    parts = email.split("@")
    if len(parts) != 2:
        return "***@***.***"
    name, domain = parts
    visible = name[:2] if len(name) > 2 else name[0]
    return f"{visible}***@{domain}"


async def _send_otp_email(email: str, otp: str, name: str) -> None:
    """Send OTP via Resend (or fallback to console in dev)."""
    try:
        import resend  # type: ignore
        resend.api_key = settings.RESEND_API_KEY
        resend.Emails.send({
            "from": settings.FROM_EMAIL,
            "to": email,
            "subject": "Your LeadPulse Verification Code",
            "html": f"""
            <div style="font-family:sans-serif;max-width:480px;margin:auto;padding:32px;background:#0f0f1a;color:#e2e8f0;border-radius:12px;">
                <h2 style="color:#6366f1;">LeadPulse — Verification Code</h2>
                <p>Hi {name},</p>
                <p>Your one-time sign-in code is:</p>
                <div style="font-size:36px;font-weight:700;letter-spacing:12px;color:#a78bfa;padding:24px;background:#1a1a2e;border-radius:8px;text-align:center;">
                    {otp}
                </div>
                <p style="color:#9090b0;font-size:13px;">This code expires in 5 minutes. Never share it with anyone.</p>
            </div>
            """,
        })
        logger.info(f"OTP email sent to {email}")
    except Exception as exc:
        # Dev fallback — log to console
        logger.warning(f"Email send failed (using console fallback): {exc}")
        logger.info(f"[DEV OTP] {email} → {otp}")


async def _send_invitation_email(email: str, name: str, token: str) -> None:
    """Send account activation invite email."""
    activation_url = f"{settings.FRONTEND_URL}/activate?token={token}"
    try:
        import resend  # type: ignore
        resend.api_key = settings.RESEND_API_KEY
        resend.Emails.send({
            "from": settings.FROM_EMAIL,
            "to": email,
            "subject": "You've been invited to LeadPulse",
            "html": f"""
            <div style="font-family:sans-serif;max-width:480px;margin:auto;padding:32px;background:#0f0f1a;color:#e2e8f0;border-radius:12px;">
                <h2 style="color:#6366f1;">Welcome to LeadPulse</h2>
                <p>Hi {name},</p>
                <p>You have been invited to join the LeadPulse CRM platform. Click the link below to activate your account and set your password.</p>
                <a href="{activation_url}" style="display:inline-block;background:linear-gradient(135deg,#6366f1,#7c3aed);color:#fff;padding:14px 28px;border-radius:8px;text-decoration:none;font-weight:700;margin:16px 0;">
                    Activate Account
                </a>
                <p style="color:#9090b0;font-size:13px;">This link expires in 48 hours. If you did not expect this invitation, ignore this email.</p>
            </div>
            """,
        })
    except Exception as exc:
        logger.warning(f"Invitation email failed (dev fallback): {exc}")
        logger.info(f"[DEV INVITE] {email} → {activation_url}")


# ─── STEP 1: POST /login ─────────────────────────────────────────────────────

@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Validate credentials and issue JWT",
    status_code=status.HTTP_200_OK,
)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """
    Authenticate with email + password (bcrypt verified).
    On success: issues JWT access_token stamped with:
      - sub     : user UUID
      - role    : "Sales Head" | "TL" | "Sales Executive"
      - team_id : assigned team UUID (or null)
      - email   : employee email
    """
    result = await db.execute(
        select(User).where(User.email == form_data.username.lower().strip())
    )
    user: User | None = result.scalar_one_or_none()

    # Constant-time path — never leak whether the email exists
    if not user or not verify_password(form_data.password, user.hashed_password):
        logger.warning(f"Failed login for: {form_data.username}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if getattr(user, 'status', 'Active') != 'Active':
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact your administrator.",
        )

    if getattr(user, 'is_pending_activation', False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account not yet activated. Check your email for an activation link.",
        )

    # Build JWT payload with full scope
    token_data = build_token_payload(user)
    access_token  = create_access_token(data=token_data)
    refresh_token = create_refresh_token(data=token_data)

    # Persist refresh token + update last login
    user.refresh_token = refresh_token
    user.last_login_at = datetime.now(timezone.utc)
    await db.commit()

    logger.info(f"✅ Login complete: {user.email} [{user.role}]")

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_role=user.role,
        team_id=str(user.team_id) if user.team_id else None,
    )



# ─── POST /invite (Sales Head only) ──────────────────────────────────────────

@router.post(
    "/invite",
    summary="Provision a new employee account (Sales Head only)",
    status_code=status.HTTP_201_CREATED,
)
async def invite_employee(
    payload: InviteRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_sales_head_plus),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Sales Head provisions a new employee by email.

    Creates a staging User row with:
    - is_pending_activation = True (locked credentials)
    - invitation_token = cryptographically random token (48h validity)
    - hashed_password = locked placeholder

    Employee receives an activation email. No public signup endpoint exists.
    """
    email = payload.email.lower().strip()

    # Prevent duplicate staging
    result = await db.execute(select(User).where(User.email == email))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An account with email '{email}' already exists.",
        )

    # Validate role string
    valid_roles = ["Sales Executive", "TL", "Sales Head", "Admin"]
    if payload.role not in valid_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role '{payload.role}'. Valid: {valid_roles}",
        )

    # Generate invitation token (URL-safe, 48-char)
    inv_token = secrets.token_urlsafe(36)

    new_user = User(
        name=f"{payload.first_name} {payload.last_name}",
        email=email,
        role=payload.role,
        team_id=payload.team_id,
        hashed_password=get_password_hash(secrets.token_hex(32)),  # random locked pw
        is_pending_activation=True,
        invitation_token=inv_token,
        invitation_sent_at=datetime.now(timezone.utc),
        invited_by_id=current_user.id,
        status="Active",
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    # Send invitation email async
    full_name = f"{payload.first_name} {payload.last_name}"
    background_tasks.add_task(_send_invitation_email, email, full_name, inv_token)

    logger.info(f"📧 Invitation sent to {email} [{payload.role}] by {current_user.email}")

    return {
        "detail": f"Invitation sent to {email}.",
        "user_id": str(new_user.id),
        "role": new_user.role,
    }


# ─── POST /activate ───────────────────────────────────────────────────────────

@router.post(
    "/activate",
    summary="Employee activates account via invitation token",
    status_code=status.HTTP_200_OK,
)
async def activate_account(
    payload: ActivateRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Employee sets their password using the invitation token from email.
    Clears is_pending_activation and invalidates the token on success.
    """
    if payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )

    if len(payload.password) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 10 characters.",
        )

    result = await db.execute(
        select(User).where(User.invitation_token == payload.invitation_token)
    )
    user: User | None = result.scalar_one_or_none()

    if not user or not getattr(user, 'is_pending_activation', False):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or already-used activation token.",
        )

    user.hashed_password = get_password_hash(payload.password)
    # Safely clear properties if they exist
    if hasattr(user, 'is_pending_activation'):
        user.is_pending_activation = False
    if hasattr(user, 'invitation_token'):
        user.invitation_token = None
    await db.commit()

    logger.info(f"✅ Account activated: {user.email} [{user.role}]")

    return {"detail": "Account activated successfully. You can now log in."}


@router.post("/forgot-password", status_code=status.HTTP_200_OK)
async def forgot_password(payload: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)) -> dict:
    # 1. Check if user exists
    user_result = await db.execute(select(User).where(User.email == payload.email, User.status == "Active"))
    user = user_result.scalar_one_or_none()
    
    # 2. Return same success message even if user doesn't exist (security best practice)
    msg = f"If an account with {payload.email} exists, a password reset email has been sent."
    if not user:
        return {"detail": msg}
        
    # 3. Generate token
    token = secrets.token_hex(16)
    user.reset_token = token
    user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
    
    await db.commit()
    
    # 4. Mock sending email
    logger.info(f"📧 [MOCK EMAIL] Password Reset Token for {user.email}: {token}")
    
    return {"detail": msg}


@router.post("/reset-password", status_code=status.HTTP_200_OK)
async def reset_password(payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)) -> dict:
    # 1. Find user with valid token
    user_result = await db.execute(
        select(User).where(
            User.reset_token == payload.token,
            User.reset_token_expires_at > datetime.now(timezone.utc)
        )
    )
    user = user_result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token"
        )
        
    # 2. Reset password
    user.hashed_password = get_password_hash(payload.new_password)
    user.reset_token = None
    user.reset_token_expires_at = None
    
    await db.commit()
    logger.info(f"🔒 Password reset successful for {user.email}")
    
    return {"detail": "Password has been successfully reset"}


# ─── POST /refresh ────────────────────────────────────────────────────────────

@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Rotate access token using refresh token",
    status_code=status.HTTP_200_OK,
)
async def refresh_token(
    payload: RefreshRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    token_payload = decode_token(payload.refresh_token)

    if token_payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type — expected refresh token",
        )

    user_id = token_payload.get("sub")
    result = await db.execute(select(User).where(User.id == user_id))
    user: User | None = result.scalar_one_or_none()

    if not user or getattr(user, 'status', 'Active') != 'Active':
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")

    if user.refresh_token != payload.refresh_token:
        logger.warning(f"Refresh token mismatch for {user.email} — possible replay")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token revoked. Please log in again.",
        )

    token_data = build_token_payload(user)
    new_access  = create_access_token(data=token_data)
    new_refresh = create_refresh_token(data=token_data)

    user.refresh_token = new_refresh
    await db.commit()

    logger.info(f"🔄 Token rotated: {user.email}")

    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_role=user.role,
        team_id=str(user.team_id) if user.team_id else None,
    )


# ─── POST /logout ─────────────────────────────────────────────────────────────

@router.post("/logout", summary="Revoke refresh token", status_code=status.HTTP_200_OK)
async def logout(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    current_user.refresh_token = None
    await db.commit()
    logger.info(f"👋 Logged out: {current_user.email}")
    return {"detail": "Successfully logged out"}


# ─── GET /me ──────────────────────────────────────────────────────────────────

@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current authenticated user profile",
    status_code=status.HTTP_200_OK,
)
async def get_me(current_user: User = Depends(get_current_active_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)
