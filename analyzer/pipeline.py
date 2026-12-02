"""End-to-end local resume analysis orchestration pipeline."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from analyzer.ats_scorer import calculate_ats_score
from analyzer.job_matcher import match_resume_to_job
from analyzer.recommendations import generate_recommendations
from analyzer.resume_parser import parse_resume
from analyzer.role_profiles import get_role_profile
from analyzer.skill_extractor import extract_skills
from analyzer.text_preprocessing import analyze_preprocessed_text


def run_resume_analysis(
    file_path: Path | str,
    original_filename: str,
    target_role_id: str | None = None,
    custom_job_description: str | None = None,
    spacy_model: str = "en_core_web_sm",
    min_chars: int = 30,
    max_chars: int = 200_000,
) -> dict[str, Any]:
    """Execute the complete local NLP resume analysis pipeline and return a JSON-serializable dict."""
    parsed = parse_resume(
        file_path=file_path,
        original_filename=original_filename,
        min_chars=min_chars,
        max_chars=max_chars,
    )
    preprocessed = analyze_preprocessed_text(parsed.text, model_name=spacy_model)
    skills = extract_skills(preprocessed.cleaned_text, model_name=spacy_model)
    role_profile = get_role_profile(target_role_id)

    job_match = match_resume_to_job(
        preprocessed_resume=preprocessed,
        resume_skills=skills,
        role_profile=role_profile,
        custom_job_description=custom_job_description,
        model_name=spacy_model,
    )
    ats_result = calculate_ats_score(
        parsed=parsed,
        preprocessed=preprocessed,
        skills=skills,
        job_match=job_match,
    )
    recs = generate_recommendations(
        preprocessed=preprocessed,
        job_match=job_match,
        ats_result=ats_result,
    )

    return {
        "document": {
            "file_name": Path(original_filename).name,
            "file_type": parsed.file_type,
            "page_count": parsed.page_count,
            "char_count": parsed.char_count,
            "word_count": preprocessed.word_count,
            "sentence_count": preprocessed.sentence_count,
            "bullet_count": preprocessed.bullet_count,
            "nlp_engine": preprocessed.nlp_engine,
            "warnings": parsed.warnings,
        },
        "sections": {
            "detected": preprocessed.detected_sections,
            "experience_detected": ats_result.quality_report.experience_detected if ats_result.quality_report else False,
            "education_detected": ats_result.quality_report.education_detected if ats_result.quality_report else False,
            "skills_detected": ats_result.quality_report.skills_section_detected if ats_result.quality_report else False,
            "projects_detected": ats_result.quality_report.projects_detected if ats_result.quality_report else False,
            "summary_detected": ats_result.quality_report.summary_detected if ats_result.quality_report else False,
            "certifications_detected": ats_result.quality_report.certifications_detected if ats_result.quality_report else False,
            "contact_signals": preprocessed.contact_signals,
        },
        "skills": {
            "technical": skills.technical_skills,
            "soft": skills.soft_skills,
            "by_category": skills.skills_by_category,
            "mentions": skills.skill_mentions,
            "total_count": len(skills.all_skills),
        },
        "job_match": asdict(job_match),
        "ats": {
            "total_score": ats_result.total_score,
            "grade": ats_result.grade,
            "disclaimer": ats_result.disclaimer,
            "criteria": ats_result.criteria,
            "summary_evaluation": asdict(ats_result.summary_evaluation) if ats_result.summary_evaluation else {},
            "quality_report": asdict(ats_result.quality_report) if ats_result.quality_report else {},
        },
        "recommendations": {
            "improvements": recs.improvement_recommendations,
            "keywords": recs.keyword_suggestions,
            "projects": recs.project_recommendations,
        },
    }
