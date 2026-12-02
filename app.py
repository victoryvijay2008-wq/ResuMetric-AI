"""Flask application factory, authentication, authorization, CSRF, rate limiting, and routes."""

from __future__ import annotations

import io
import uuid
from pathlib import Path
from typing import Any

from flask import (
    Flask,
    Response,
    abort,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import secure_filename

from analyzer.pipeline import run_resume_analysis
from analyzer.report_generator import (
    generate_json_report,
    generate_markdown_report,
    generate_pdf_bytes,
)
from analyzer.resume_parser import (
    EmptyResumeError,
    ResumeParserError,
    ResumeValidationError,
    get_allowed_extension,
)
from analyzer.role_profiles import get_role_profile, list_target_roles
from config import BaseConfig, get_config_class, validate_runtime_config
from database.db import (
    DuplicateEmailError,
    clear_history,
    create_user,
    delete_analysis,
    get_analysis_by_id,
    get_dashboard_stats,
    get_user_by_email,
    get_user_by_id,
    init_db,
    list_analyses,
    save_analysis,
)
from security.auth import (
    dummy_verify_password,
    hash_password,
    login_required,
    safe_next_url,
    validate_registration_input,
    verify_password,
)
from security.csrf import get_csrf_token, validate_csrf_request
from security.logging_config import configure_logging
from security.rate_limiter import SlidingWindowRateLimiter

CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)


def _safe_temp_upload_path(upload_dir: Path, filename: str) -> Path:
    """Create a collision-free, traversal-safe temporary path inside upload_dir."""
    safe_name = secure_filename(filename)[:120]
    if not safe_name:
        raise ResumeValidationError("Invalid filename.")
    ext = get_allowed_extension(safe_name)
    unique_name = f"{uuid.uuid4().hex}_{safe_name}"
    if not unique_name.lower().endswith(f".{ext}"):
        unique_name = f"{unique_name}.{ext}"

    root = upload_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    candidate = (root / unique_name).resolve()
    if candidate.parent != root:
        raise ResumeValidationError("Unsafe upload path rejected.")
    return candidate


def _client_ip() -> str:
    """Return remote client address cleanly for rate limiting."""
    return (request.remote_addr or "127.0.0.1").strip()


def create_app(config_object: type[BaseConfig] | dict[str, Any] | None = None) -> Flask:
    """Create and configure the hardened Flask application."""
    app = Flask(__name__)

    default_cfg = get_config_class()
    app.config.from_object(default_cfg)

    if isinstance(config_object, dict):
        app.config.update(config_object)
    elif config_object is not None:
        app.config.from_object(config_object)

    validate_runtime_config(app.config)

    for folder_key in ("UPLOAD_FOLDER", "REPORTS_FOLDER", "INSTANCE_FOLDER", "BACKUPS_FOLDER", "LOGS_FOLDER"):
        Path(app.config[folder_key]).mkdir(parents=True, exist_ok=True)
    init_db(Path(app.config["DATABASE_PATH"]))
    configure_logging(app)

    trusted_hops = int(app.config.get("TRUSTED_PROXY_HOPS", 0) or 0)
    if trusted_hops > 0:
        app.wsgi_app = ProxyFix(  # type: ignore[method-assign]
            app.wsgi_app,
            x_for=trusted_hops,
            x_proto=trusted_hops,
            x_host=trusted_hops,
            x_port=trusted_hops,
        )

    rate_limiter = SlidingWindowRateLimiter()
    app.extensions["rate_limiter"] = rate_limiter

    def _check_rate_limit(bucket: str, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        if not app.config.get("RATE_LIMIT_ENABLED", True):
            return True, 0
        return rate_limiter.check(f"{bucket}:{key}", limit=limit, window_seconds=window_seconds)

    def _rate_limit_response(retry_after: int, template: str | None = None, **ctx: Any):
        msg = f"Too many requests. Please wait {retry_after} second(s) before trying again."
        if request.path.startswith("/api/") or template is None:
            resp = jsonify({"ok": False, "error": msg})
            resp.status_code = 429
            resp.headers["Retry-After"] = str(retry_after)
            return resp
        html = render_template(template, error=msg, **ctx)
        resp = Response(html, status=429)
        resp.headers["Retry-After"] = str(retry_after)
        return resp

    @app.before_request
    def load_authenticated_user() -> None:
        g.current_user = None
        user_id = session.get("user_id")
        if isinstance(user_id, int):
            user = get_user_by_id(Path(app.config["DATABASE_PATH"]), user_id)
            if user is not None:
                g.current_user = user
            else:
                session.clear()

    @app.before_request
    def enforce_csrf():
        return validate_csrf_request()

    @app.context_processor
    def inject_globals() -> dict[str, Any]:
        uid = g.current_user["id"] if getattr(g, "current_user", None) else None
        stats = get_dashboard_stats(Path(app.config["DATABASE_PATH"]), user_id=uid)
        return {
            "app_name": app.config.get("APP_NAME", "ResuMetric AI"),
            "app_version": app.config.get("APP_VERSION", "1.1.0"),
            "current_user": getattr(g, "current_user", None),
            "nav_stats": stats,
            "csrf_token": get_csrf_token,
        }

    @app.after_request
    def apply_security_headers(response: Response) -> Response:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
        response.headers.setdefault("Content-Security-Policy", CSP_POLICY)
        if app.config.get("ENABLE_HSTS") and (request.is_secure or int(app.config.get("TRUSTED_PROXY_HOPS", 0)) > 0):
            max_age = int(app.config.get("HSTS_MAX_AGE", 31_536_000))
            response.headers.setdefault(
                "Strict-Transport-Security",
                f"max-age={max_age}; includeSubDomains",
            )
        if not request.path.startswith("/static/"):
            response.headers.setdefault("Cache-Control", "no-store, max-age=0")
        return response

    @app.errorhandler(413)
    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_err: Exception) -> tuple[Response, int] | tuple[str, int]:
        max_mb = round(app.config["MAX_CONTENT_LENGTH"] / (1024 * 1024), 1)
        message = f"Uploaded file exceeds the maximum allowed size of {max_mb} MB."
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": message}), 413
        return render_template("analyze.html", roles=list_target_roles(), error=message), 413

    @app.errorhandler(404)
    def handle_not_found(_err: Exception):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "Resource not found."}), 404
        return (
            render_template(
                "error.html",
                code=404,
                title="Not Found",
                message="The requested analysis or page does not exist or is not accessible to your account.",
            ),
            404,
        )

    # ------------------------------------------------------------------
    # Authentication Routes
    # ------------------------------------------------------------------
    @app.route("/register", methods=["GET", "POST"])
    def register_page() -> str | Response:
        if g.current_user is not None:
            return redirect(url_for("analyze_page"))

        if request.method == "GET":
            return render_template("register.html", error=None, form_data={})

        allowed, retry_after = _check_rate_limit(
            "auth",
            _client_ip(),
            int(app.config.get("AUTH_RATE_LIMIT", 10)),
            int(app.config.get("AUTH_RATE_WINDOW_SECONDS", 300)),
        )
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""

        if not allowed:
            return _rate_limit_response(
                retry_after,
                template="register.html",
                form_data={"full_name": full_name, "email": email},
            )

        errors = validate_registration_input(full_name, email, password, confirm)
        if errors:
            return (
                render_template(
                    "register.html",
                    error=" ".join(errors),
                    form_data={"full_name": full_name, "email": email},
                ),
                400,
            )

        try:
            pwd_hash = hash_password(password)
            user_id = create_user(Path(app.config["DATABASE_PATH"]), full_name, email, pwd_hash)
        except DuplicateEmailError:
            return (
                render_template(
                    "register.html",
                    error="An account with this email already exists. Please sign in instead.",
                    form_data={"full_name": full_name, "email": email},
                ),
                409,
            )

        session.clear()
        session.permanent = True
        session["user_id"] = user_id
        get_csrf_token()
        app.logger.info("auth.register_success user_id=%s ip=%s", user_id, _client_ip())
        return redirect(url_for("analyze_page"))

    @app.route("/login", methods=["GET", "POST"])
    def login_page() -> str | Response:
        if g.current_user is not None:
            return redirect(safe_next_url("analyze_page"))

        next_param = request.args.get("next", "")
        if request.method == "GET":
            return render_template("login.html", error=None, email="", next_url=next_param)

        allowed, retry_after = _check_rate_limit(
            "auth",
            _client_ip(),
            int(app.config.get("AUTH_RATE_LIMIT", 10)),
            int(app.config.get("AUTH_RATE_WINDOW_SECONDS", 300)),
        )
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        next_form = request.form.get("next", "")

        if not allowed:
            app.logger.warning("auth.rate_limited ip=%s", _client_ip())
            return _rate_limit_response(
                retry_after,
                template="login.html",
                email=email,
                next_url=next_form,
            )

        user = get_user_by_email(Path(app.config["DATABASE_PATH"]), email) if email else None
        if user is None:
            dummy_verify_password(password)
            app.logger.warning("auth.login_failed reason=unknown_or_invalid ip=%s", _client_ip())
            return (
                render_template(
                    "login.html",
                    error="Invalid email or password.",
                    email=email,
                    next_url=next_form,
                ),
                401,
            )

        if not verify_password(user["password_hash"], password):
            app.logger.warning("auth.login_failed user_id=%s ip=%s", user["id"], _client_ip())
            return (
                render_template(
                    "login.html",
                    error="Invalid email or password.",
                    email=email,
                    next_url=next_form,
                ),
                401,
            )

        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        get_csrf_token()
        app.logger.info("auth.login_success user_id=%s ip=%s", user["id"], _client_ip())
        return redirect(safe_next_url("analyze_page"))

    @app.post("/logout")
    @login_required
    def logout_action() -> Response:
        uid = g.current_user["id"]
        session.clear()
        app.logger.info("auth.logout user_id=%s ip=%s", uid, _client_ip())
        return redirect(url_for("landing"))

    # ------------------------------------------------------------------
    # Public & Protected Page Routes
    # ------------------------------------------------------------------
    @app.get("/")
    def landing() -> str:
        uid = g.current_user["id"] if g.current_user else None
        stats = get_dashboard_stats(Path(app.config["DATABASE_PATH"]), user_id=uid)
        roles = list_target_roles()
        return render_template("index.html", roles=roles, stats=stats)

    @app.get("/about")
    def about_page() -> str:
        return render_template("about.html", roles=list_target_roles())

    @app.get("/analyze")
    @login_required
    def analyze_page() -> str:
        roles = list_target_roles()
        selected_role = request.args.get("role", "python-developer")
        return render_template(
            "analyze.html",
            roles=roles,
            selected_role=selected_role,
            max_upload_mb=round(app.config["MAX_CONTENT_LENGTH"] / (1024 * 1024), 1),
        )

    @app.get("/results")
    @login_required
    def results_latest() -> str | Response:
        stats = get_dashboard_stats(Path(app.config["DATABASE_PATH"]), user_id=g.current_user["id"])
        if stats["latest_id"]:
            return redirect(url_for("results_detail", analysis_id=stats["latest_id"]))
        return render_template("results.html", record=None)

    @app.get("/results/<int:analysis_id>")
    @login_required
    def results_detail(analysis_id: int) -> str:
        record = get_analysis_by_id(
            Path(app.config["DATABASE_PATH"]),
            analysis_id,
            user_id=g.current_user["id"],
        )
        if record is None:
            abort(404)
        return render_template("results.html", record=record)

    @app.get("/skills-gap")
    @login_required
    def skills_gap_latest() -> str | Response:
        stats = get_dashboard_stats(Path(app.config["DATABASE_PATH"]), user_id=g.current_user["id"])
        if stats["latest_id"]:
            return redirect(url_for("skills_gap_detail", analysis_id=stats["latest_id"]))
        return render_template("skills_gap.html", record=None, history=[])

    @app.get("/skills-gap/<int:analysis_id>")
    @login_required
    def skills_gap_detail(analysis_id: int) -> str:
        db_path = Path(app.config["DATABASE_PATH"])
        uid = g.current_user["id"]
        record = get_analysis_by_id(db_path, analysis_id, user_id=uid)
        if record is None:
            abort(404)
        history = list_analyses(db_path, user_id=uid, limit=15)
        return render_template("skills_gap.html", record=record, history=history)

    @app.get("/history")
    @login_required
    def history_page() -> str:
        db_path = Path(app.config["DATABASE_PATH"])
        uid = g.current_user["id"]
        role_filter = request.args.get("role", "").strip() or None
        records = list_analyses(db_path, user_id=uid, limit=100, role_filter=role_filter)
        stats = get_dashboard_stats(db_path, user_id=uid)
        roles = list_target_roles()
        return render_template(
            "history.html",
            records=records,
            stats=stats,
            roles=roles,
            role_filter=role_filter or "",
        )

    # ------------------------------------------------------------------
    # JSON API Endpoints
    # ------------------------------------------------------------------
    @app.get("/health")
    def health() -> tuple[Response, int]:
        return jsonify({"status": "ok", "app": app.config["APP_NAME"]}), 200

    @app.get("/api/roles")
    def api_roles() -> tuple[Response, int]:
        return jsonify({"ok": True, "roles": list_target_roles()}), 200

    @app.post("/api/analyze")
    @login_required
    def api_analyze() -> Response | tuple[Response, int]:
        uid = g.current_user["id"]
        allowed, retry_after = _check_rate_limit(
            "upload",
            f"{uid}:{_client_ip()}",
            int(app.config.get("UPLOAD_RATE_LIMIT", 10)),
            int(app.config.get("UPLOAD_RATE_WINDOW_SECONDS", 60)),
        )
        if not allowed:
            app.logger.warning("upload.rate_limited user_id=%s ip=%s", uid, _client_ip())
            return _rate_limit_response(retry_after)

        if "resume" not in request.files:
            return jsonify({"ok": False, "error": "Please select a PDF or DOCX resume file to upload."}), 400

        uploaded_file = request.files["resume"]
        if not uploaded_file or not uploaded_file.filename or not uploaded_file.filename.strip():
            return jsonify({"ok": False, "error": "No resume file selected."}), 400

        raw_filename = Path(uploaded_file.filename).name
        try:
            get_allowed_extension(raw_filename)
        except ResumeValidationError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

        target_role_id = (request.form.get("target_role") or "software-engineer").strip()
        role_profile = get_role_profile(target_role_id)

        custom_jd = (request.form.get("job_description") or "").strip()
        max_jd = int(app.config.get("MAX_JOB_DESCRIPTION_CHARS", 20_000))
        if len(custom_jd) > max_jd:
            return jsonify({
                "ok": False,
                "error": f"Job description exceeds maximum length of {max_jd:,} characters.",
            }), 400

        temp_path: Path | None = None
        try:
            temp_path = _safe_temp_upload_path(Path(app.config["UPLOAD_FOLDER"]), raw_filename)
            uploaded_file.save(str(temp_path))

            analysis = run_resume_analysis(
                file_path=temp_path,
                original_filename=secure_filename(raw_filename)[:180] or "resume",
                target_role_id=role_profile["id"],
                custom_job_description=custom_jd or None,
                spacy_model=app.config.get("SPACY_MODEL", "en_core_web_sm"),
                min_chars=int(app.config.get("MIN_RESUME_TEXT_CHARS", 30)),
                max_chars=int(app.config.get("MAX_RESUME_TEXT_CHARS", 200_000)),
            )

            analysis_id = save_analysis(Path(app.config["DATABASE_PATH"]), analysis, user_id=uid)
            app.logger.info(
                "analysis.completed user_id=%s analysis_id=%s role=%s",
                uid,
                analysis_id,
                role_profile["id"],
            )
            return jsonify({
                "ok": True,
                "analysis_id": analysis_id,
                "redirect_url": url_for("results_detail", analysis_id=analysis_id),
                "skills_gap_url": url_for("skills_gap_detail", analysis_id=analysis_id),
                "analysis": analysis,
            }), 200

        except (ResumeValidationError, EmptyResumeError, ResumeParserError) as exc:
            app.logger.warning("upload.rejected user_id=%s error_type=%s", uid, type(exc).__name__)
            return jsonify({"ok": False, "error": str(exc)}), 400
        except Exception:
            app.logger.exception("Unexpected error during resume analysis.")
            return jsonify({"ok": False, "error": "An unexpected internal error occurred while analyzing the resume."}), 500
        finally:
            if app.config.get("DELETE_UPLOADS_AFTER_ANALYSIS", True) and temp_path and temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    app.logger.warning("Failed to remove temporary upload: %s", temp_path.name)

    @app.get("/api/history")
    @login_required
    def api_history() -> tuple[Response, int]:
        db_path = Path(app.config["DATABASE_PATH"])
        uid = g.current_user["id"]
        role_filter = request.args.get("role", "").strip() or None
        limit_raw = request.args.get("limit", "50")
        try:
            limit = int(limit_raw)
        except ValueError:
            return jsonify({"ok": False, "error": "Invalid limit parameter."}), 400
        records = list_analyses(db_path, user_id=uid, limit=limit, role_filter=role_filter)
        stats = get_dashboard_stats(db_path, user_id=uid)
        return jsonify({"ok": True, "records": records, "stats": stats}), 200

    @app.get("/api/analysis/<int:analysis_id>")
    @login_required
    def api_get_analysis(analysis_id: int) -> tuple[Response, int]:
        record = get_analysis_by_id(
            Path(app.config["DATABASE_PATH"]),
            analysis_id,
            user_id=g.current_user["id"],
        )
        if record is None:
            return jsonify({"ok": False, "error": "Analysis record not found."}), 404
        return jsonify({"ok": True, "record": record}), 200

    @app.delete("/api/history/<int:analysis_id>")
    @login_required
    def api_delete_analysis(analysis_id: int) -> Response | tuple[Response, int]:
        uid = g.current_user["id"]
        allowed, retry_after = _check_rate_limit(
            "api_write",
            f"{uid}:{_client_ip()}",
            int(app.config.get("API_WRITE_RATE_LIMIT", 30)),
            int(app.config.get("API_WRITE_RATE_WINDOW_SECONDS", 60)),
        )
        if not allowed:
            app.logger.warning("upload.rate_limited user_id=%s ip=%s", uid, _client_ip())
            return _rate_limit_response(retry_after)

        deleted = delete_analysis(Path(app.config["DATABASE_PATH"]), analysis_id, user_id=uid)
        if not deleted:
            return jsonify({"ok": False, "error": "Analysis record not found."}), 404
        return jsonify({"ok": True, "deleted_id": analysis_id}), 200

    @app.post("/api/history/clear")
    @login_required
    def api_clear_history() -> Response | tuple[Response, int]:
        uid = g.current_user["id"]
        allowed, retry_after = _check_rate_limit(
            "api_write",
            f"{uid}:{_client_ip()}",
            int(app.config.get("API_WRITE_RATE_LIMIT", 30)),
            int(app.config.get("API_WRITE_RATE_WINDOW_SECONDS", 60)),
        )
        if not allowed:
            app.logger.warning("upload.rate_limited user_id=%s ip=%s", uid, _client_ip())
            return _rate_limit_response(retry_after)

        removed = clear_history(Path(app.config["DATABASE_PATH"]), user_id=uid)
        return jsonify({"ok": True, "removed_count": removed}), 200

    @app.get("/api/report/<int:analysis_id>/download")
    @login_required
    def api_download_report(analysis_id: int) -> Response | tuple[Response, int]:
        record = get_analysis_by_id(
            Path(app.config["DATABASE_PATH"]),
            analysis_id,
            user_id=g.current_user["id"],
        )
        if record is None:
            return jsonify({"ok": False, "error": "Analysis record not found."}), 404

        fmt = (request.args.get("format") or "pdf").strip().lower()
        analysis = record["analysis"]
        safe_stem = secure_filename(Path(record["file_name"]).stem) or f"analysis_{analysis_id}"

        if fmt == "pdf":
            pdf_name = f"{safe_stem}_report_{analysis_id}.pdf"
            pdf_bytes = generate_pdf_bytes(analysis=analysis, analysis_id=analysis_id)
            return send_file(
                io.BytesIO(pdf_bytes),
                mimetype="application/pdf",
                as_attachment=True,
                download_name=pdf_name,
            )
        if fmt in {"md", "markdown", "txt"}:
            ext = "txt" if fmt == "txt" else "md"
            md_content = generate_markdown_report(analysis, analysis_id=analysis_id)
            return Response(
                md_content,
                mimetype="text/markdown; charset=utf-8",
                headers={
                    "Content-Disposition": f'attachment; filename="{safe_stem}_report_{analysis_id}.{ext}"'
                },
            )
        if fmt == "json":
            json_content = generate_json_report(analysis)
            return Response(
                json_content,
                mimetype="application/json; charset=utf-8",
                headers={
                    "Content-Disposition": f'attachment; filename="{safe_stem}_report_{analysis_id}.json"'
                },
            )

        return jsonify({"ok": False, "error": "Unsupported report format. Use pdf, md, txt, or json."}), 400

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
