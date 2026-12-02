# ResuMetric AI — Production Deployment & Operations Guide

> **Note:** This document describes how to deploy ResuMetric AI safely on Windows using Waitress behind an HTTPS reverse proxy. Do not bind Waitress directly to `0.0.0.0` on a public interface without TLS termination.

---

## 1. Environment Variables (Required & Optional)

| Variable | Required in Prod | Default | Purpose |
| :--- | :---: | :--- | :--- |
| `AI_RESUME_ANALYZER_ENV` | **Yes** | `development` | Set to `production` to enforce `ProductionConfig`. |
| `AI_RESUME_ANALYZER_SECRET` | **Yes** | *(none in prod)* | Strong random secret (`>= 32` chars). Startup aborts if missing or weak. Generate with `python -c "import secrets; print(secrets.token_hex(32))"`. |
| `AI_RESUME_ANALYZER_HOST` | No | `127.0.0.1` | Loopback bind address behind Nginx/Caddy/IIS. |
| `AI_RESUME_ANALYZER_PORT` | No | `8000` | Waitress listen port. |
| `AI_RESUME_ANALYZER_THREADS` | No | `8` | Waitress worker thread count. |
| `AI_RESUME_ANALYZER_TRUSTED_PROXIES` | Conditional | `0` | Number of trusted reverse-proxy hops (`1` when behind a local reverse proxy). Keep `0` if not behind a trusted proxy so `X-Forwarded-*` headers are ignored. |
| `AI_RESUME_ANALYZER_ENABLE_HSTS` | No | `1` | Emits `Strict-Transport-Security: max-age=31536000; includeSubDomains` when `request.is_secure` or `TRUSTED_PROXY_HOPS > 0`. |
| `AI_RESUME_ANALYZER_LOG_LEVEL` | No | `INFO` | Application log level (`INFO`, `WARNING`, `ERROR`). |

Example Windows PowerShell startup (do **not** expose `127.0.0.1:8000` directly):
```powershell
$env:AI_RESUME_ANALYZER_ENV = "production"
$env:AI_RESUME_ANALYZER_SECRET = "<64-char-random-hex>"
$env:AI_RESUME_ANALYZER_TRUSTED_PROXIES = "1"
.\.venv\Scripts\python.exe wsgi.py
```

---

## 2. HTTPS, HSTS, Domain & Reverse-Proxy Setup

- **Domain & TLS:** Point your domain's DNS (`A`/`AAAA`) to a reverse proxy (**Caddy**, **Nginx**, or **IIS ARR**) with automated TLS certificates (e.g., Let's Encrypt / ACME) enforcing **TLS 1.2+ / TLS 1.3** and redirecting HTTP (`:80`) → HTTPS (`:443`).
- **HSTS:** Enabled in `ProductionConfig` (`max-age=31536000; includeSubDomains`) and reinforced at the proxy only once HTTPS is verified working for the domain.
- **Trusted Proxy Headers:** `ProxyFix` is **disabled by default** (`TRUSTED_PROXY_HOPS=0`). Set `AI_RESUME_ANALYZER_TRUSTED_PROXIES=1` **only** when the reverse proxy strips/overwrites client `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, and `X-Forwarded-Port` headers.

Example **Nginx** server block:
```nginx
server {
    listen 443 ssl http2;
    server_name resumetric.example.com;

    ssl_certificate     /path/to/fullchain.pem;
    ssl_certificate_key /path/to/privkey.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;

    client_max_body_size 6m;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
    }
}
```

---

## 3. SQLite WAL Concurrency, Backup & Restore

- **WAL Mode:** `init_db()` enables `PRAGMA journal_mode = WAL`, `PRAGMA synchronous = NORMAL`, `PRAGMA busy_timeout = 5000`, and `timeout=15.0` for safe multi-threaded reads/writes under Waitress.
- **Online Backup (WAL-safe):** Never copy `.db` files with raw `Copy-Item` while Waitress is writing; use `sqlite3.Connection.backup()` via:
  ```powershell
  .\.venv\Scripts\python.exe scripts\db_backup.py backup --label daily
  ```
- **Verify Integrity:**
  ```powershell
  .\.venv\Scripts\python.exe scripts\db_backup.py verify --file instance\resume_analyzer.db
  ```
- **Restore (creates automatic pre-restore snapshot first):**
  ```powershell
  .\.venv\Scripts\python.exe scripts\db_backup.py restore --file instance\backups\<backup_file>.db
  ```
- **Windows Scheduled Task:** Schedule `scripts\db_backup.py backup` daily and prune backups older than your retention window (e.g., 30 days) onto encrypted off-host storage.

---

## 4. File Storage, Temporary Uploads & Data Retention

- **`uploads/`:** Ephemeral staging only; UUID-prefixed temporary files are deleted in a `finally:` block immediately after extraction. Never serve `uploads/` statically.
- **`reports/`:** PDF, Markdown, and JSON reports are generated in memory (`io.BytesIO` / `Response`) and streamed directly without persisting user resume reports on disk.
- **`instance/resume_analyzer.db`:** Stores user accounts (Argon2id hashes) and per-user analysis summaries (`summary_evaluation.excerpt` redacts emails/phones). Users can delete individual analyses or clear their own history anytime.
- **`instance/logs/resumetric.log`:** Rotating log (5 MB × 5 files) filtered by `PIIRedactingFilter` to scrub emails, phones, passwords, cookies, and CSRF tokens.
- **OS Permissions:** Restrict `instance/`, `uploads/`, and `reports/` ACLs on Windows so only the dedicated service account running Waitress has read/write access.

---

## 5. Production Deployment Checklist

- [ ] Dedicated low-privilege Windows service account created for Waitress.
- [ ] `AI_RESUME_ANALYZER_ENV=production` and strong 64+ char `AI_RESUME_ANALYZER_SECRET` configured in service environment.
- [ ] `SESSION_COOKIE_SECURE=True` verified over HTTPS (`Set-Cookie` has `Secure; HttpOnly; SameSite=Lax`).
- [ ] Reverse proxy configured with TLS 1.2+/1.3, HTTP→HTTPS redirect, `client_max_body_size 6m`, and stripped/re-written `X-Forwarded-*` headers (`AI_RESUME_ANALYZER_TRUSTED_PROXIES=1`).
- [ ] Firewall blocks direct external access to Waitress port (`127.0.0.1:8000` only).
- [ ] Daily scheduled SQLite online backup (`scripts/db_backup.py backup`) and off-host encrypted backup copy configured.
- [ ] Log rotation (`instance/logs/resumetric.log`) and periodic backup retention cleanup verified.
- [ ] Complete `pytest` suite (`.\.venv\Scripts\python.exe -m pytest -v`) passes on target server before cutover.

---

## 6. Remaining Operational & Architectural Risks

1. **In-memory rate limiting is single-process only:** Works cleanly for single-process multi-threaded Waitress; if scaling horizontally across multiple processes or servers, switch to Redis-backed rate limiting (`Flask-Limiter`).
2. **No self-service password reset / email verification:** Adding forgot-password flows later requires a transactional email provider or local SMTP relay.
3. **SQLite single-writer bottleneck at high scale:** WAL mode handles concurrent reads and moderate writes well, but high sustained write concurrency across many users would eventually warrant migrating `database/db.py` to PostgreSQL.
4. **No automated malware/antivirus scanning on uploads:** Magic-byte, ZIP structure, and zip-bomb checks validate PDF/DOCX safety, and uploaded files are never executed; high-compliance public deployments may also pipe uploads through ClamAV before parsing.
5. **Local in-memory brute-force counters reset on process restart:** Waitress restarts clear the sliding-window rate-limiter deques.
