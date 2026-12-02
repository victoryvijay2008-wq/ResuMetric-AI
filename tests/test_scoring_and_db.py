"""Tests for job matching, ATS scoring, recommendations, report generation, and SQLite DB."""

from __future__ import annotations

from pathlib import Path

import pymupdf

from analyzer.ats_scorer import calculate_ats_score
from analyzer.job_matcher import match_resume_to_job
from analyzer.pipeline import run_resume_analysis
from analyzer.recommendations import generate_recommendations
from analyzer.report_generator import generate_markdown_report, generate_pdf_report
from analyzer.resume_parser import parse_resume
from analyzer.role_profiles import get_role_profile, list_target_roles
from analyzer.skill_extractor import extract_skills
from analyzer.text_preprocessing import analyze_preprocessed_text
from database.db import (
    clear_history,
    create_user,
    delete_analysis,
    get_analysis_by_id,
    get_dashboard_stats,
    init_db,
    list_analyses,
    save_analysis,
)
from security.auth import hash_password


def test_all_ten_target_roles_present():
    roles = list_target_roles()
    titles = {r["title"] for r in roles}
    expected = {
        "Python Developer",
        "Java Developer",
        "Full Stack Developer",
        "AI Engineer",
        "Machine Learning Engineer",
        "Data Scientist",
        "Data Analyst",
        "Software Engineer",
        "Web Developer",
        "DevOps Engineer",
    }
    assert expected == titles


def test_job_matching_custom_jd_and_missing_skills(sample_pdf_file: Path):
    parsed = parse_resume(sample_pdf_file, "resume.pdf")
    prep = analyze_preprocessed_text(parsed.text)
    skills = extract_skills(prep.cleaned_text)
    role = get_role_profile("python-developer")

    custom_jd = (
        "Looking for a Python Developer skilled in Python, Flask, PostgreSQL, Docker, "
        "Kubernetes, Terraform, and GraphQL for cloud microservices."
    )
    match = match_resume_to_job(prep, skills, role, custom_job_description=custom_jd)
    assert match.has_custom_jd is True
    assert match.tfidf_cosine_similarity > 0
    assert "Python" in match.matched_technical_skills
    assert "Flask" in match.matched_technical_skills
    assert "Kubernetes" in match.missing_core_skills
    assert "Terraform" in match.missing_core_skills
    assert "GraphQL" in match.missing_core_skills


def test_ats_scoring_transparent_criteria_and_disclaimer(sample_pdf_file: Path):
    parsed = parse_resume(sample_pdf_file, "resume.pdf")
    prep = analyze_preprocessed_text(parsed.text)
    skills = extract_skills(prep.cleaned_text)
    role = get_role_profile("python-developer")
    match = match_resume_to_job(prep, skills, role)
    ats = calculate_ats_score(parsed, prep, skills, match)

    assert 65 <= ats.total_score <= 100
    assert len(ats.criteria) == 5
    criteria_sum = round(sum(c["earned"] for c in ats.criteria), 1)
    assert abs(criteria_sum - ats.total_score) <= 0.2
    assert "does not guarantee" in ats.disclaimer.lower()
    assert ats.summary_evaluation is not None
    assert ats.summary_evaluation.present is True
    assert ats.quality_report is not None
    assert ats.quality_report.experience_detected is True
    assert ats.quality_report.education_detected is True


def test_recommendations_and_projects_tied_to_missing_skills(sample_pdf_file: Path):
    parsed = parse_resume(sample_pdf_file, "resume.pdf")
    prep = analyze_preprocessed_text(parsed.text)
    skills = extract_skills(prep.cleaned_text)
    # Match a Python resume against DevOps Engineer to trigger clear skill gaps
    role = get_role_profile("devops-engineer")
    match = match_resume_to_job(prep, skills, role)
    ats = calculate_ats_score(parsed, prep, skills, match)
    recs = generate_recommendations(prep, match, ats)

    assert len(recs.improvement_recommendations) >= 1
    assert len(recs.keyword_suggestions) >= 1
    assert len(recs.project_recommendations) >= 1
    all_covered = {
        skill
        for proj in recs.project_recommendations
        for skill in proj["addresses_missing_skills"]
    }
    assert len(all_covered & set(match.missing_core_skills)) >= 1


def test_report_generation_pdf_and_markdown(sample_pdf_file: Path, tmp_path: Path):
    analysis = run_resume_analysis(sample_pdf_file, "resume.pdf", target_role_id="python-developer")
    md = generate_markdown_report(analysis, analysis_id=1)
    assert "# AI Resume Analysis Report (#1)" in md
    assert "Python Developer" in md

    pdf_path = generate_pdf_report(analysis, tmp_path, "test_report.pdf", analysis_id=1)
    assert pdf_path.exists()
    doc = pymupdf.open(str(pdf_path))
    assert len(doc) >= 1
    extracted = "\n".join(p.get_text("text") for p in doc)
    doc.close()
    assert "ResuMetric AI" in extracted


def test_sqlite_database_crud_and_stats(sample_pdf_file: Path, tmp_path: Path):
    db_path = tmp_path / "test_history.db"
    init_db(db_path)

    user_a = create_user(db_path, "User A", "a@example.com", hash_password("AlphaPass1"))
    user_b = create_user(db_path, "User B", "b@example.com", hash_password("BetaPass1"))

    a1 = run_resume_analysis(sample_pdf_file, "resume_v1.pdf", target_role_id="python-developer")
    a2 = run_resume_analysis(sample_pdf_file, "resume_v2.pdf", target_role_id="ai-engineer")

    id1 = save_analysis(db_path, a1, user_id=user_a)
    id2 = save_analysis(db_path, a2, user_id=user_a)
    assert id2 > id1

    all_rows = list_analyses(db_path, user_id=user_a)
    assert len(all_rows) == 2
    assert all_rows[0]["id"] == id2
    assert list_analyses(db_path, user_id=user_b) == []

    filtered = list_analyses(db_path, user_id=user_a, role_filter="python-developer")
    assert len(filtered) == 1
    assert filtered[0]["id"] == id1

    fetched = get_analysis_by_id(db_path, id1, user_id=user_a)
    assert fetched is not None
    assert fetched["analysis"]["job_match"]["target_role_id"] == "python-developer"
    assert get_analysis_by_id(db_path, id1, user_id=user_b) is None

    stats = get_dashboard_stats(db_path, user_id=user_a)
    assert stats["total_analyses"] == 2
    assert stats["latest_id"] == id2

    assert delete_analysis(db_path, id1, user_id=user_b) is False
    assert delete_analysis(db_path, id1, user_id=user_a) is True
    assert get_analysis_by_id(db_path, id1, user_id=user_a) is None

    removed = clear_history(db_path, user_id=user_a)
    assert removed == 1
    assert list_analyses(db_path, user_id=user_a) == []
