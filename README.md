<<<<<<< HEAD
# ResuMetric AI — Local AI Resume Analyzer & ATS Readiness Platform

**ResuMetric AI** is a privacy-first, 100% local AI Resume Analyzer built with **Python, Flask, SQLite (WAL mode), spaCy, scikit-learn, PyMuPDF, python-docx, Argon2id, and vendored Chart.js**. It runs completely offline after installation—requiring **no paid APIs, no API keys, and no external cloud AI services or CDNs**.

---

## System Architecture

```mermaid
flowchart TD
    U[Browser / Client UI<br/>HTML5 + CSS3 + JS + Local Chart.js] -->|HTTPS / Reverse Proxy| W[Waitress WSGI / Flask App<br/>CSRF + Rate Limiter + Security Headers]
    W --> AUTH[Auth & Session Guard<br/>Argon2id + HttpOnly Cookie]
    W --> PARSER[Secure Resume Parser<br/>Magic Bytes + PyMuPDF + python-docx]
    PARSER -->|Temp file deleted immediately| NLP[spaCy Preprocessing & Section Detector<br/>en_core_web_sm + Metrics + Action Verbs]
    NLP --> SKILLS[Rule & PhraseMatcher Skill Extractor<br/>Tech & Soft Skills Taxonomy]
    SKILLS --> MATCH[TF-IDF + Cosine Similarity Matcher<br/>10 Role Profiles + Custom JD]
    MATCH --> ATS[Transparent Heuristic ATS Scorer<br/>5 Weighted Criteria + Summary Eval]
    ATS --> RECS[Actionable Recommendations<br/>Improvements + Keywords + Projects]
    RECS --> DB[(SQLite WAL Database<br/>Users + Per-User Isolated Analyses)]
    RECS --> EXPORT[In-Memory Report Exporter<br/>PyMuPDF PDF + Markdown + JSON]
```

---

## Feature Documentation

- **Secure PDF & DOCX Parsing:** Validates file extensions, magic bytes (`%PDF-`), ZIP container integrity (`word/document.xml`), and zip-bomb limits (`<= 50 MB` uncompressed), rejecting malformed, encrypted, and scanned image-only PDFs cleanly.
- **Local NLP Preprocessing (`spaCy`):** Normalizes technical tokens (`C++`, `C#`, `.NET`, `Node.js`, `Scikit-learn`, `CI/CD`), lemmatizes tokens, counts quantified metrics and action verbs, and detects standard sections (*Summary, Experience, Education, Skills, Projects, Certifications*).
- **Automatic Technical & Soft Skill Extraction:** Uses spaCy `PhraseMatcher` and boundary-aware regex rules to map aliases to canonical skills across domains.
- **10 Target Job Roles + Custom Job Descriptions:** Built-in profiles for *Python Developer, Java Developer, Full Stack Developer, AI Engineer, Machine Learning Engineer, Data Scientist, Data Analyst, Software Engineer, Web Developer,* and *DevOps Engineer*, plus custom JD input up to 20,000 characters.
- **TF-IDF & Cosine Similarity Matching (`scikit-learn`):** Evaluates lexical/bigram similarity against a multi-role IDF reference corpus alongside weighted core/secondary/soft skill alignment and keyword coverage.
- **Transparent Estimated ATS Compatibility Score:** 100-point rubric across Section & Contact Completeness (25), Keyword & Role Alignment (30), Quantified Impact & Action Verbs (20), Professional Summary Quality (10), and Formatting & Parseability (15). Includes an explicit disclaimer that estimated scores do not guarantee passing any company's proprietary ATS.
- **Skills Gap Dashboard & Recommendations:** Interactive Chart.js radar, bar, doughnut, and score-progression visualizations paired with prioritized improvements, keyword placement tips, and portfolio project blueprints targeting missing skills.
- **In-Memory Downloadable Reports:** Exports formatted PDF (generated via PyMuPDF), Markdown, and JSON reports directly over `BytesIO` without leaving user files on disk.
- **Multi-User Isolation & Security:** Argon2id password hashing, per-user SQLite ownership (`WHERE id = ? AND user_id = ?`), session-bound CSRF protection, sliding-window rate limiting, strict CSP (`script-src 'self'`), and PII-redacting rotating logs.
- **100% Offline Frontend:** Chart.js v4.4.3 is vendored in `static/js/chart.umd.min.js` with native system font stacks—zero external CDN requests.

---

## Screenshots

| Landing Page | Resume Analyzer |
| :---: | :---: |
| ![Landing Page](docs/screenshots/desktop_home.png) | ![Resume Analyzer](docs/screenshots/desktop_analyze.png) |

| Analysis Results & ATS Rubric | Skills Gap Dashboard |
| :---: | :---: |
| ![Analysis Results](docs/screenshots/desktop_results.png) | ![Skills Gap Dashboard](docs/screenshots/desktop_skills_gap.png) |

| Analysis History | Mobile Responsive Results (`375×812`) |
| :---: | :---: |
| ![Analysis History](docs/screenshots/desktop_history.png) | ![Mobile Results](docs/screenshots/mobile_results.png) |

---

## Installation & Setup (Windows 11)

1. **Create and activate a virtual environment** (Python 3.11–3.13 recommended):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install Python dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Download the local spaCy English model:**
   ```powershell
   python -m spacy download en_core_web_sm
   ```

---

## Running Locally & Testing

Start the local development server (loopback only at `http://127.0.0.1:5000`):
```powershell
.\.venv\Scripts\python.exe app.py
```

Run the full automated test suite (38 tests covering parsing, NLP, scoring, database, security, and production config):
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

See [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) for a walkthrough script and [docs/PRODUCTION_DEPLOYMENT.md](docs/PRODUCTION_DEPLOYMENT.md) for Waitress, HTTPS/HSTS reverse-proxy setup, environment variables, and SQLite WAL backup/restore (`scripts/db_backup.py`).

---

## Known Limitations & Security Notes

- **Estimated ATS Score Disclaimer:** The 100-point ATS score is an educational readiness heuristic based on resume structure, role keywords, quantified impact, and parseability—it does **not** guarantee passing any employer's proprietary ATS.
- **No OCR for Scanned PDFs:** Image-only PDFs without an embedded text layer are rejected with guidance to export a text-based PDF or DOCX.
- **Reverse Proxy Required for Public Deployment:** Run Waitress (`wsgi.py`) strictly on `127.0.0.1` behind an HTTPS reverse proxy (Nginx/Caddy/IIS) with `AI_RESUME_ANALYZER_ENV=production`, a strong `AI_RESUME_ANALYZER_SECRET`, and `AI_RESUME_ANALYZER_TRUSTED_PROXIES=1`.
- **Single-Process Rate Limiting & SQLite Scaling:** In-memory rate limits reset on restart and apply per process; high-concurrency multi-host deployments should adopt Redis-backed rate limiting and PostgreSQL.
- **No Built-In Email Reset:** Self-service password resets and email verification are omitted to avoid external SMTP/cloud dependencies.
=======
# ResuMetric-AI
Local NLP-Powered AI Resume Analyzer
>>>>>>> 4d0afc7dfbc593e1cffbd9afeb1f261632f3f814
