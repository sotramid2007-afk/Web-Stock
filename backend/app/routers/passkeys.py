import json
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session
import webauthn
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url, options_to_json
from webauthn.helpers.exceptions import InvalidAuthenticationResponse, InvalidRegistrationResponse
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User, UserPasskey
from app.rate_limit import enforce_auth_rate_limit
from app.schemas import (
    PasskeyLoginOptionsRequest,
    PasskeyLoginVerifyRequest,
    PasskeyOptionsResponse,
    PasskeyOut,
    PasskeyRegisterVerifyRequest,
    TokenResponse,
    UserOut,
)
from app.security import create_access_token

router = APIRouter(prefix="/api/auth/passkeys", tags=["Passkey Authentication (WebAuthn)"])


@dataclass
class _ChallengeRecord:
    challenge: bytes
    purpose: str  # "registration" | "authentication"
    user_id: Optional[int]
    expires_at: float


class OneTimeChallengeStore:
    """Thread-safe in-memory store for single-use WebAuthn challenges with 5-minute TTL."""

    def __init__(self, ttl_seconds: int = 300):
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._store: Dict[str, _ChallengeRecord] = {}

    def _prune_locked(self, now: float):
        expired = [k for k, rec in self._store.items() if rec.expires_at <= now]
        for k in expired:
            del self._store[k]

    def create(self, challenge: bytes, purpose: str, user_id: Optional[int] = None) -> str:
        challenge_id = secrets.token_urlsafe(24)
        now = time.monotonic()
        with self._lock:
            self._prune_locked(now)
            self._store[challenge_id] = _ChallengeRecord(
                challenge=challenge,
                purpose=purpose,
                user_id=user_id,
                expires_at=now + self._ttl,
            )
        return challenge_id

    def consume(
        self, challenge_id: str, purpose: str, expected_user_id: Optional[int] = None
    ) -> Optional[bytes]:
        now = time.monotonic()
        with self._lock:
            self._prune_locked(now)
            record = self._store.pop(challenge_id, None)
        if not record:
            return None
        if record.purpose != purpose:
            return None
        if expected_user_id is not None and record.user_id != expected_user_id:
            return None
        return record.challenge


challenge_store = OneTimeChallengeStore(ttl_seconds=300)


# ---------------------------------------------------------------------------
# Manage Current User's Registered Passkeys (Settings -> Security)
# ---------------------------------------------------------------------------
@router.get("", response_model=List[PasskeyOut])
def list_my_passkeys(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    passkeys = (
        db.execute(
            select(UserPasskey)
            .where(UserPasskey.user_id == current_user.id)
            .order_by(desc(UserPasskey.created_at))
        )
        .scalars()
        .all()
    )
    return [PasskeyOut.model_validate(pk) for pk in passkeys]


@router.delete("/{passkey_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_passkey(
    passkey_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    passkey = (
        db.execute(
            select(UserPasskey).where(
                UserPasskey.id == passkey_id,
                UserPasskey.user_id == current_user.id,
            )
        )
        .scalar_one_or_none()
    )
    if not passkey:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Passkey device not found.",
        )

    db.delete(passkey)
    db.commit()


# ---------------------------------------------------------------------------
# Passkey Registration Flow (Logged-in Users)
# ---------------------------------------------------------------------------
@router.post("/register/options", response_model=PasskeyOptionsResponse)
def generate_passkey_registration_options(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    existing = (
        db.execute(select(UserPasskey).where(UserPasskey.user_id == current_user.id))
        .scalars()
        .all()
    )

    exclude_credentials = [
        PublicKeyCredentialDescriptor(id=base64url_to_bytes(pk.credential_id))
        for pk in existing
    ]

    options = webauthn.generate_registration_options(
        rp_id=settings.rp_id,
        rp_name=settings.rp_name,
        user_id=str(current_user.id).encode("utf-8"),
        user_name=current_user.email,
        user_display_name=current_user.username,
        exclude_credentials=exclude_credentials,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.PREFERRED,
        ),
    )

    challenge_id = challenge_store.create(
        challenge=options.challenge,
        purpose="registration",
        user_id=current_user.id,
    )

    return PasskeyOptionsResponse(
        challenge_id=challenge_id,
        options=json.loads(options_to_json(options)),
    )


@router.post(
    "/register/verify",
    response_model=PasskeyOut,
    status_code=status.HTTP_201_CREATED,
)
def verify_passkey_registration(
    payload: PasskeyRegisterVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    expected_challenge = challenge_store.consume(
        payload.challenge_id,
        purpose="registration",
        expected_user_id=current_user.id,
    )
    if not expected_challenge:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Registration challenge expired or already used. Please try again.",
        )

    try:
        verified = webauthn.verify_registration_response(
            credential=payload.credential,
            expected_challenge=expected_challenge,
            expected_rp_id=settings.rp_id,
            expected_origin=settings.webauthn_origins_list,
            require_user_verification=False,
        )
    except (InvalidRegistrationResponse, ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Passkey registration verification failed: {exc}",
        )

    credential_id_b64 = bytes_to_base64url(verified.credential_id)

    duplicate = db.execute(
        select(UserPasskey).where(UserPasskey.credential_id == credential_id_b64)
    ).scalar_one_or_none()
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This passkey credential is already registered.",
        )

    clean_device_name = payload.device_name.strip() or "Passkey Device"
    passkey = UserPasskey(
        user_id=current_user.id,
        credential_id=credential_id_b64,
        public_key=verified.credential_public_key,
        sign_count=verified.sign_count,
        device_name=clean_device_name,
    )
    db.add(passkey)
    db.commit()
    db.refresh(passkey)
    return PasskeyOut.model_validate(passkey)


# ---------------------------------------------------------------------------
# Passkey Login / Authentication Flow (Passwordless or Identifier-Scoped)
# ---------------------------------------------------------------------------
@router.post(
    "/login/options",
    response_model=PasskeyOptionsResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def generate_passkey_login_options(
    payload: PasskeyLoginOptionsRequest,
    db: Session = Depends(get_db),
):
    settings = get_settings()
    allow_credentials: Optional[List[PublicKeyCredentialDescriptor]] = None

    if payload.identifier and payload.identifier.strip():
        ident = payload.identifier.strip()
        user = db.execute(
            select(User).where(or_(User.username == ident, User.email == ident.lower()))
        ).scalar_one_or_none()
        if user:
            user_keys = (
                db.execute(select(UserPasskey).where(UserPasskey.user_id == user.id))
                .scalars()
                .all()
            )
            if user_keys:
                allow_credentials = [
                    PublicKeyCredentialDescriptor(id=base64url_to_bytes(pk.credential_id))
                    for pk in user_keys
                ]

    options = webauthn.generate_authentication_options(
        rp_id=settings.rp_id,
        allow_credentials=allow_credentials,
        user_verification=UserVerificationRequirement.PREFERRED,
    )

    challenge_id = challenge_store.create(
        challenge=options.challenge,
        purpose="authentication",
        user_id=None,
    )

    return PasskeyOptionsResponse(
        challenge_id=challenge_id,
        options=json.loads(options_to_json(options)),
    )


@router.post(
    "/login/verify",
    response_model=TokenResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def verify_passkey_login(
    payload: PasskeyLoginVerifyRequest,
    db: Session = Depends(get_db),
):
    settings = get_settings()
    expected_challenge = challenge_store.consume(
        payload.challenge_id,
        purpose="authentication",
    )
    if not expected_challenge:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passkey sign-in challenge expired or already used. Please try again.",
        )

    raw_cred_id = payload.credential.get("id") or payload.credential.get("rawId")
    if not raw_cred_id or not isinstance(raw_cred_id, str):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing credential identifier in WebAuthn response.",
        )

    passkey = db.execute(
        select(UserPasskey).where(UserPasskey.credential_id == raw_cred_id)
    ).scalar_one_or_none()
    if not passkey:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unrecognized passkey. Please sign in with your password or register this device first.",
        )

    try:
        verified = webauthn.verify_authentication_response(
            credential=payload.credential,
            expected_challenge=expected_challenge,
            expected_rp_id=settings.rp_id,
            expected_origin=settings.webauthn_origins_list,
            credential_public_key=passkey.public_key,
            credential_current_sign_count=passkey.sign_count,
            require_user_verification=False,
        )
    except (InvalidAuthenticationResponse, ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Passkey authentication failed: {exc}",
        )

    user = db.get(User, passkey.user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Associated user account no longer exists.",
        )

    passkey.sign_count = verified.new_sign_count
    db.commit()

    token = create_access_token(subject=str(user.id), role=user.role)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))
