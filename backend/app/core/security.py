import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
import phonenumbers

from app.core.config import get_settings


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def generate_numeric_otp(length: int) -> str:
    upper = 10 ** length
    val = secrets.randbelow(upper)
    return str(val).zfill(length)


def hash_secret(raw_value: str) -> str:
    settings = get_settings()
    return hmac.new(
        settings.JWT_SECRET_KEY.encode("utf-8"),
        raw_value.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_hashed_secret(raw_value: str, expected_hash: str) -> bool:
    computed = hash_secret(raw_value)
    return hmac.compare_digest(computed, expected_hash)


def normalize_phone_number(raw_phone: Optional[str], default_region: str = "IN") -> Optional[str]:
    if not raw_phone or not raw_phone.strip():
        return None
    parsed = phonenumbers.parse(raw_phone.strip(), default_region)
    if not phonenumbers.is_valid_number(parsed):
        raise ValueError("Invalid phone number")
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def create_access_token(user_id: str, role: str, extra: Optional[Dict[str, Any]] = None) -> str:
    settings = get_settings()
    now = utc_now()
    payload: Dict[str, Any] = {
        "sub": user_id,
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: str, session_id: str) -> str:
    settings = get_settings()
    now = utc_now()
    payload = {
        "sub": user_id,
        "sid": session_id,
        "type": "refresh",
        "jti": secrets.token_urlsafe(16),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str, expected_type: str = "access") -> Dict[str, Any]:
    settings = get_settings()
    payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Unexpected token type")
    return payload
