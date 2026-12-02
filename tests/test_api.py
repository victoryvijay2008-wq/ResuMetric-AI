"""End-to-end tests for Flask routes, API endpoints, offline assets, and upload cleanup."""

from __future__ import annotations

import io
from pathlib import Path

from tests.conftest import STRONG_PYTHON_RESUME_TEXT, build_pdf_bytes


def test_all_pages_render_cleanly(auth_client):
    client, _token = auth_client
    for route in ("/", "/analyze", "/results", "/skills-gap", "/history", "/about"):
        resp = client.get(route)
        assert resp.status_code == 200
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"


def test_health_and_roles_api(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"

    roles_resp = client.get("/api/roles")
    assert roles_resp.status_code == 200
    roles = roles_resp.get_json()["roles"]
    assert len(roles) == 10


def test_api_analyze_pdf_and_verify_temp_upload_deleted(auth_client, test_app):
    client, csrf_token = auth_client
    pdf_bytes = build_pdf_bytes(STRONG_PYTHON_RESUME_TEXT)
    data = {
        "resume": (io.BytesIO(pdf_bytes), "../../evil_path/alex_resume.pdf"),
        "target_role": "python-developer",
        "job_description": "Seeking Python Developer with Flask, PostgreSQL, Docker, Pytest, CI/CD.",
    }
    resp = client.post(
        "/api/analyze",
        data=data,
        headers={"X-CSRFToken": csrf_token},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["ok"] is True
    analysis_id = payload["analysis_id"]
    assert payload["analysis"]["document"]["file_name"] == "alex_resume.pdf"

    # Security check: temporary upload must be deleted immediately after analysis
    upload_dir = Path(test_app.config["UPLOAD_FOLDER"])
    leftover_files = [p for p in upload_dir.iterdir() if p.name != ".gitkeep"]
    assert leftover_files == []

    # Verify results & skills-gap detail pages render for this analysis ID
    assert client.get(f"/results/{analysis_id}").status_code == 200
    assert client.get(f"/skills-gap/{analysis_id}").status_code == 200

    # Verify report downloads (PDF, Markdown, JSON) leave zero leftover files on disk
    pdf_dl = client.get(f"/api/report/{analysis_id}/download?format=pdf")
    assert pdf_dl.status_code == 200
    assert pdf_dl.mimetype == "application/pdf"
    assert pdf_dl.data.startswith(b"%PDF-")

    reports_dir = Path(test_app.config["REPORTS_FOLDER"])
    leftover_reports = [p for p in reports_dir.iterdir() if p.name != ".gitkeep"]
    assert leftover_reports == []

    md_dl = client.get(f"/api/report/{analysis_id}/download?format=md")
    assert md_dl.status_code == 200
    assert b"# AI Resume Analysis Report" in md_dl.data

    json_dl = client.get(f"/api/report/{analysis_id}/download?format=json")
    assert json_dl.status_code == 200
    assert json_dl.get_json()["job_match"]["target_role_id"] == "python-developer"


def test_api_analyze_docx_and_history_endpoints(auth_client, sample_docx_file: Path):
    client, csrf_token = auth_client
    with sample_docx_file.open("rb") as fh:
        resp = client.post(
            "/api/analyze",
            data={"resume": (fh, "candidate.docx"), "target_role": "ai-engineer"},
            headers={"X-CSRFToken": csrf_token},
            content_type="multipart/form-data",
        )
    assert resp.status_code == 200
    aid = resp.get_json()["analysis_id"]

    hist = client.get("/api/history")
    assert hist.status_code == 200
    assert len(hist.get_json()["records"]) == 1

    single = client.get(f"/api/analysis/{aid}")
    assert single.status_code == 200

    delete_resp = client.delete(f"/api/history/{aid}", headers={"X-CSRFToken": csrf_token})
    assert delete_resp.status_code == 200
    assert client.get(f"/api/analysis/{aid}").status_code == 404


def test_api_rejects_invalid_and_oversized_uploads(auth_client):
    client, csrf_token = auth_client
    headers = {"X-CSRFToken": csrf_token}

    # Missing file
    r1 = client.post("/api/analyze", data={"target_role": "python-developer"}, headers=headers)
    assert r1.status_code == 400

    # Unsupported extension
    r2 = client.post(
        "/api/analyze",
        data={"resume": (io.BytesIO(b"hello"), "script.py"), "target_role": "python-developer"},
        headers=headers,
        content_type="multipart/form-data",
    )
    assert r2.status_code == 400

    # Spoofed PDF bytes
    r3 = client.post(
        "/api/analyze",
        data={"resume": (io.BytesIO(b"not a real pdf"), "fake.pdf"), "target_role": "python-developer"},
        headers=headers,
        content_type="multipart/form-data",
    )
    assert r3.status_code == 400

    # Oversized upload (> 2 MB test limit)
    big_payload = b"%PDF-1.4\n" + (b"A" * (3 * 1024 * 1024))
    r4 = client.post(
        "/api/analyze",
        data={"resume": (io.BytesIO(big_payload), "huge.pdf"), "target_role": "python-developer"},
        headers=headers,
        content_type="multipart/form-data",
    )
    assert r4.status_code == 413


def test_offline_assets_and_zero_external_cdn_links(auth_client, client):
    authed, _token = auth_client
    chart_resp = authed.get("/static/js/chart.umd.min.js")
    assert chart_resp.status_code == 200
    assert b"Chart.js v4.4.3" in chart_resp.data[:400]

    for asset in ("/static/css/style.css", "/static/js/main.js", "/static/js/charts.js"):
        assert authed.get(asset).status_code == 200

    for route in ("/login", "/register"):
        resp = client.get(route)
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)
        assert "/static/js/chart.umd.min.js" in html
        assert "cdn.jsdelivr.net" not in html
        assert "fonts.googleapis.com" not in html
        assert "fonts.gstatic.com" not in html

    for route in ("/", "/analyze", "/results", "/skills-gap", "/history", "/about"):
        resp = authed.get(route)
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)
        assert "/static/js/chart.umd.min.js" in html
        assert "cdn.jsdelivr.net" not in html
        assert "fonts.googleapis.com" not in html
        assert "fonts.gstatic.com" not in html
