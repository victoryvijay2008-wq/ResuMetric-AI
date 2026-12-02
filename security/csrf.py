"""Session-bound CSRF protection for HTML forms and fetch API requests."""

from __future__ import annotations

import hmac
import secrets
from urllib.parse import urlparse

from flask import current_app, jsonify, render_template, request, session


def get_csrf_token() -> str:
    """Return the current session's CSRF token, generating one if absent."""
    token = session.get("_csrf_token")
    if not token or not isinstance(token, str):
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def _origin_matches_host() -> bool:
    """Verify Origin/Referer matches host when provided by the browser."""
    host = request.host.lower()
    origin = request.headers.get("Origin")
    if origin:
        parsed = urlparse(origin)
        if parsed.netloc.lower() != host:
            return False
    referer = request.headers.get("Referer")
    if referer:
        parsed = urlparse(referer)
        if parsed.netloc and parsed.netloc.lower() != host:
            return False
    return True


def validate_csrf_request():
    """Enforce CSRF token + same-origin check on state-changing HTTP methods."""
    if request.method in ("GET", "HEAD", "OPTIONS", "TRACE"):
        return None
    if not current_app.config.get("CSRF_ENABLED", True):
        return None

    if not _origin_matches_host():
        msg = "Cross-origin state-changing request rejected."
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": msg}), 403
        return render_template("error.html", code=403, title="Forbidden", message=msg), 403

    expected = session.get("_csrf_token")
    provided = request.headers.get("X-CSRFToken") or request.form.get("csrf_token")
    if not expected or not provided or not hmac.compare_digest(str(expected), str(provided)):
        msg = "Invalid or missing CSRF token. Please refresh the page and try again."
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": msg}), 403
        return render_template("error.html", code=403, title="Security Check Failed", message=msg), 403

    return None
