"""
Authentication and signed-token handler for QueryMind (Phase 12).

Purpose:
    Provides password hashing (PBKDF2-HMAC-SHA256) and HMAC-SHA256 signed
    bearer tokens using Python's standard library—keeping authentication simple,
    secure, and free of fragile native C dependencies.
"""

import base64
from dataclasses import dataclass
import hashlib
import hmac
import json
import os
import re
import secrets
from threading import Lock
import time
from typing import Dict, Optional, Set


AUTH_SECRET_KEY = os.getenv("AUTH_SECRET_KEY", "querymind-dev-secret-change-in-prod")
TOKEN_EXPIRE_SECONDS = int(os.getenv("TOKEN_EXPIRE_SECONDS", "86400"))  # 24 hours


@dataclass(frozen=True)
class UserAccount:
    """Represents an authenticated QueryMind user."""

    username: str
    role: str
    full_name: str


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a random salt."""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        100_000,
    ).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plain password against a stored `salt$digest` hash."""
    if "$" not in stored_hash:
        return False
    salt, expected_digest = stored_hash.split("$", 1)
    candidate = hash_password(password, salt=salt).split("$", 1)[1]
    return hmac.compare_digest(candidate, expected_digest)


# Demo users for Phase 12 development & testing (replace with DB users in prod)
_DEMO_USERS: Dict[str, Dict[str, str]] = {
    "admin": {
        "password_hash": hash_password("admin123", salt="qm_admin_salt"),
        "role": "admin",
        "full_name": "QueryMind Admin",
    },
    "analyst": {
        "password_hash": hash_password("analyst123", salt="qm_analyst_salt"),
        "role": "analyst",
        "full_name": "Business Analyst",
    },
    "hr_user": {
        "password_hash": hash_password("hr123", salt="qm_hr_salt"),
        "role": "hr_viewer",
        "full_name": "HR Specialist",
    },
}


def authenticate_user(username: str, password: str) -> Optional[UserAccount]:
    """Validate username and password, returning a UserAccount or None."""
    user_record = _DEMO_USERS.get(username.strip().lower())
    if not user_record:
        return None
    if not verify_password(password, user_record["password_hash"]):
        return None
    return UserAccount(
        username=username.strip().lower(),
        role=user_record["role"],
        full_name=user_record["full_name"],
    )


def create_access_token(user: UserAccount) -> str:
    """Create a signed, expiring bearer token for an authenticated user."""
    payload = {
        "sub": user.username,
        "role": user.role,
        "full_name": user.full_name,
        "exp": int(time.time()) + TOKEN_EXPIRE_SECONDS,
    }
    payload_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(payload_bytes).decode("utf-8").rstrip("=")

    sig = hmac.new(
        AUTH_SECRET_KEY.encode("utf-8"),
        payload_b64.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).decode("utf-8").rstrip("=")
    return f"{payload_b64}.{sig_b64}"


# Token revocation set (populated on /auth/logout)
_REVOKED_TOKENS: Set[str] = set()
_USER_LOCK = Lock()


def validate_password_policy(password: str) -> Optional[str]:
    """Enforce minimum password strength: >= 8 chars, at least 1 letter and 1 digit."""
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password):
        return "Password must contain at least one letter."
    if not re.search(r"\d", password):
        return "Password must contain at least one digit."
    return None


def register_user(
    username: str,
    password: str,
    full_name: str,
    role: str = "viewer",
) -> UserAccount:
    """Register a new user account (never allows self-registration as admin)."""
    clean_username = username.strip().lower()
    if len(clean_username) < 3:
        raise ValueError("Username must be at least 3 characters long.")

    policy_err = validate_password_policy(password)
    if policy_err:
        raise ValueError(policy_err)

    safe_role = role if role in ("analyst", "viewer", "hr_viewer") else "viewer"

    with _USER_LOCK:
        if clean_username in _DEMO_USERS:
            raise ValueError(f"Username '{clean_username}' is already registered.")
        _DEMO_USERS[clean_username] = {
            "password_hash": hash_password(password),
            "role": safe_role,
            "full_name": full_name.strip() or clean_username,
        }

    return UserAccount(
        username=clean_username,
        role=safe_role,
        full_name=full_name.strip() or clean_username,
    )


def revoke_token(token: str) -> None:
    """Mark a bearer token as revoked so it cannot be reused after logout."""
    if token:
        with _USER_LOCK:
            _REVOKED_TOKENS.add(token)


def decode_access_token(token: str) -> Optional[UserAccount]:
    """Verify token signature, expiration, and revocation status."""
    if not token or "." not in token:
        return None
    with _USER_LOCK:
        if token in _REVOKED_TOKENS:
            return None
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(
            AUTH_SECRET_KEY.encode("utf-8"),
            payload_b64.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        expected_b64 = base64.urlsafe_b64encode(expected_sig).decode("utf-8").rstrip("=")

        if not hmac.compare_digest(sig_b64, expected_b64):
            return None

        # Restore base64 padding before decoding
        padded = payload_b64 + "=" * (-len(payload_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))

        if int(payload.get("exp", 0)) < int(time.time()):
            return None

        return UserAccount(
            username=payload["sub"],
            role=payload["role"],
            full_name=payload.get("full_name", payload["sub"]),
        )
    except (ValueError, KeyError, json.JSONDecodeError):
        return None
