"""Production WSGI entrypoint for Windows using Waitress.

Binds strictly to 127.0.0.1 by default so an HTTPS reverse proxy (Nginx/Caddy/IIS)
terminates TLS and forwards traffic locally.
"""

from __future__ import annotations

import os

from waitress import serve

from app import create_app
from config import ProductionConfig


def create_production_app():
    """Build the WSGI application enforcing ProductionConfig."""
    os.environ.setdefault("AI_RESUME_ANALYZER_ENV", "production")
    return create_app(ProductionConfig)


def main() -> None:
    application = create_production_app()
    host = os.environ.get("AI_RESUME_ANALYZER_HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = int(os.environ.get("AI_RESUME_ANALYZER_PORT", "8000"))
    threads = int(os.environ.get("AI_RESUME_ANALYZER_THREADS", "8"))

    # ident=None avoids advertising server/framework versions in HTTP headers
    serve(
        application,
        host=host,
        port=port,
        threads=threads,
        ident=None,
        channel_timeout=60,
        max_request_body_size=6 * 1024 * 1024,
    )


if __name__ == "__main__":
    main()
