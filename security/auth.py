"""Authentication, Argon2id password hashing, and authorization helpers."""

from __future__ import annotations

import re
from functools import wraps
from typing import Any, Callable
from urllib.parse import urlparse

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from flask import g, jsonify, redirect, request, url_for

_PASSWORD_HASHER = PasswordHasher()
# Precomputed dummy Argon2id hash to equalize login latency for unknown emails
_DUMMY_HASH = _PASSWORD_HASHER.hash("DummyPassphrase#99999")

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _PASSWORD_HASHER.hash(plain_password)


def verify_password(password_hash: str, plain_password: str) -> bool:
    """Verify a plaintext password against an Argon2id hash in constant time."""
    if not password_hash or not plain_password:
        return False
    try:
        return bool(_PASSWORD_HASHER.verify(password_hash, plain_password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def dummy_verify_password(plain_password: str) -> None:
    """Run an Argon2id verification against a dummy hash to prevent user-enumeration timing."""
    try:
        _PASSWORD_HASHER.verify(_DUMMY_HASH, plain_password or "x")
    except Exception:
        pass


def validate_registration_input(full_name: str, email: str, password: str, confirm_password: str) -> list[str]:
    """Validate user registration fields and return a list of friendly error strings."""
    errors: list[str] = []
    clean_name = full_name.strip()
    clean_email = email.strip().lower()

    if len(clean_name) < 2 or len(clean_name) > 80:
        errors.append("Full name must be between 2 and 80 characters.")
    if not clean_email or len(clean_email) > 160 or not EMAIL_PATTERN.fullmatch(clean_email):
        errors.append("Please provide a valid email address.")
    if len(password) < 8 or len(password) > 128:
        errors.append("Password must be between 8 and 128 characters.")
    else:
        if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
            errors.append("Password must include at least one letter and one number.")
    if password != confirm_password:
        errors.append("Password confirmation does not match.")
    return errors


def is_safe_redirect_target(target: str | None) -> bool:
    """Accept only local relative paths (prevents open-redirect attacks)."""
    if not target:
        return False
    cleaned = target.strip()
    if not cleaned.startswith("/") or cleaned.startswith("//") or "\\" in cleaned:
        return False
    parsed = urlparse(cleaned)
    return parsed.scheme == "" and parsed.netloc == ""


def safe_next_url(default_endpoint: str = "analyze_page") -> str:
    """Return validated ?next= URL or fallback endpoint URL."""
    candidate = request.args.get("next") or request.form.get("next")
    if is_safe_redirect_target(candidate):
        return str(candidate).strip()
    return url_for(default_endpoint)


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Require an authenticated user on HTML pages (302) and API routes (401)."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if getattr(g, "current_user", None) is None:
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "error": "Authentication required."}), 401
            next_target = request.full_path.rstrip("?") if request.query_string else request.path
            if not is_safe_redirect_target(next_target):
                next_target = url_for("analyze_page")
            return redirect(url_for("login_page", next=next_target))
        return view(*args, **kwargs)

    return wrapped
