"""Shared pytest fixtures generating synthetic PDF and DOCX resumes locally."""

from __future__ import annotations

import re
from pathlib import Path

import docx
import pymupdf
import pytest

from app import create_app


STRONG_PYTHON_RESUME_TEXT = """Alex Rivera
alex.rivera@example.com | +1 (555) 234-5678 | https://github.com/alexrivera | https://linkedin.com/in/alexrivera

Professional Summary
Backend Python Developer with 4+ years of experience building scalable REST APIs, Flask microservices, PostgreSQL data models, and automated pytest suites deployed with Docker and CI/CD.

Work Experience
Senior Python Developer — CloudScale Labs (2022 - Present)
- Architected Flask and FastAPI REST APIs serving 120k daily requests with 99.95% uptime.
- Reduced SQL query latency by 42% through PostgreSQL indexing and SQLAlchemy query tuning.
- Automated unit testing and integration tests in Pytest, achieving 94% code coverage via GitHub Actions CI/CD.
- Collaborated with frontend teams in Agile sprints and led weekly code reviews.

Software Engineer — DataFlow Systems (2020 - 2022)
- Built Python ETL pipelines and Celery workers processing 250GB monthly logs on Linux.
- Containerized backend services with Docker and Redis caching, cutting response time by 35%.

Technical Skills
Languages: Python, SQL, Bash
Frameworks & APIs: Flask, FastAPI, Django, REST APIs, SQLAlchemy
Databases & Caching: PostgreSQL, SQLite, Redis
DevOps & Testing: Docker, Git, GitHub Actions, CI/CD, Pytest, Linux, Unit Testing
Soft Skills: Communication, Collaboration, Problem Solving, Code Review

Projects
OpenTelemetry API Profiler
- Built a local profiling middleware in Python and Flask reducing endpoint debugging time by 50%.

Education
B.S. in Computer Science — State University (2016 - 2020)
"""


def build_pdf_bytes(text: str) -> bytes:
    """Render plain text into a valid multi-line PDF byte buffer via PyMuPDF."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 48
    for line in text.splitlines():
        if y > 790:
            page = doc.new_page(width=595, height=842)
            y = 48
        page.insert_text((42, y), line, fontsize=10, fontname="helv")
        y += 14
    data = doc.tobytes()
    doc.close()
    return data


def build_docx_file(path: Path, paragraphs: list[str], table_rows: list[list[str]] | None = None) -> Path:
    """Create a valid DOCX file with paragraphs and optional table cells."""
    document = docx.Document()
    for p in paragraphs:
        document.add_paragraph(p)
    if table_rows:
        table = document.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, val in enumerate(row):
                table.cell(r_idx, c_idx).text = val
    document.save(str(path))
    return path


@pytest.fixture()
def sample_pdf_file(tmp_path: Path) -> Path:
    pdf_path = tmp_path / "alex_rivera_resume.pdf"
    pdf_path.write_bytes(build_pdf_bytes(STRONG_PYTHON_RESUME_TEXT))
    return pdf_path


@pytest.fixture()
def sample_docx_file(tmp_path: Path) -> Path:
    docx_path = tmp_path / "alex_rivera_resume.docx"
    lines = [ln for ln in STRONG_PYTHON_RESUME_TEXT.splitlines() if ln.strip()]
    return build_docx_file(
        docx_path,
        lines[:-4],
        table_rows=[["Certifications", "AWS Certified Developer"], ["Additional Tools", "Nginx, Pytest"]],
    )


@pytest.fixture()
def test_app(tmp_path: Path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "pytest-secret",
        "UPLOAD_FOLDER": tmp_path / "uploads",
        "REPORTS_FOLDER": tmp_path / "reports",
        "INSTANCE_FOLDER": tmp_path / "instance",
        "DATABASE_PATH": tmp_path / "instance" / "test.db",
        "MAX_CONTENT_LENGTH": 2 * 1024 * 1024,
        "UPLOAD_RATE_LIMIT": 100,
        "AUTH_RATE_LIMIT": 100,
        "API_WRITE_RATE_LIMIT": 100,
    })
    return app


def extract_csrf(html: str) -> str:
    """Extract session CSRF token from rendered HTML meta tag."""
    match = re.search(r'<meta name="csrf-token" content="([^"]+)"', html)
    assert match is not None, "CSRF meta tag not found in HTML"
    return match.group(1)


def register_and_login(
    client,
    full_name: str = "Test User",
    email: str = "tester@example.com",
    password: str = "SecurePass123",
) -> str:
    """Register a user via HTTP form with CSRF and return active CSRF token."""
    get_resp = client.get("/register")
    token = extract_csrf(get_resp.get_data(as_text=True))
    post_resp = client.post(
        "/register",
        data={
            "csrf_token": token,
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
        follow_redirects=True,
    )
    assert post_resp.status_code == 200
    return extract_csrf(post_resp.get_data(as_text=True))


@pytest.fixture()
def client(test_app):
    return test_app.test_client()


@pytest.fixture()
def auth_client(test_app):
    """Test client authenticated as a registered user, paired with its CSRF token."""
    c = test_app.test_client()
    token = register_and_login(c)
    return c, token
