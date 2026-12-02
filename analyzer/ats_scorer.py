"""Transparent heuristic ATS compatibility scoring, quality analysis, and summary evaluation."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from analyzer.job_matcher import JobMatchResult
from analyzer.resume_parser import ParsedResume
from analyzer.skill_extractor import ExtractedSkills
from analyzer.text_preprocessing import EMAIL_RE, PHONE_RE, PreprocessedResume

ATS_DISCLAIMER = (
    "Estimated ATS compatibility score based on transparent local heuristics "
    "(section structure, keyword alignment, readability, and impact metrics). "
    "It is an educational readiness estimate and does not guarantee passing any "
    "employer's proprietary Applicant Tracking System."
)


@dataclass
class SummaryEvaluation:
    """Evaluation of the candidate's professional summary section."""

    present: bool
    score: float
    max_score: float
    word_count: int
    status: str
    feedback: list[str] = field(default_factory=list)
    excerpt: str = ""


@dataclass
class ResumeQualityReport:
    """Structural and content quality analysis of the resume."""

    word_count: int
    bullet_count: int
    quantified_metrics_count: int
    action_verbs_count: int
    experience_detected: bool
    education_detected: bool
    skills_section_detected: bool
    projects_detected: bool
    summary_detected: bool
    certifications_detected: bool
    contact_completeness: dict[str, bool] = field(default_factory=dict)
    readability_status: str = "Good"
    warnings: list[str] = field(default_factory=list)


@dataclass
class ATSScoreResult:
    """Estimated ATS compatibility score with transparent weighted criteria."""

    total_score: float
    grade: str
    disclaimer: str
    criteria: list[dict[str, Any]] = field(default_factory=list)
    summary_evaluation: SummaryEvaluation | None = None
    quality_report: ResumeQualityReport | None = None


def evaluate_professional_summary(
    preprocessed: PreprocessedResume,
    job_match: JobMatchResult,
) -> SummaryEvaluation:
    """Evaluate presence, length, role alignment, and specificity of the summary section."""
    summary_text = preprocessed.sections.get("summary", "").strip()
    if not summary_text:
        return SummaryEvaluation(
            present=False,
            score=0.0,
            max_score=10.0,
            word_count=0,
            status="missing",
            feedback=[
                "No dedicated Professional Summary section was detected.",
                f"Add a concise 3–4 line summary at the top highlighting your experience and core {job_match.target_role_title} skills.",
            ],
            excerpt="",
        )

    words = summary_text.split()
    wc = len(words)
    score = 3.0  # Present baseline
    feedback: list[str] = []

    if 25 <= wc <= 95:
        score += 3.0
        feedback.append(f"Summary length ({wc} words) is concise and recruiter-friendly.")
    elif wc < 25:
        score += 1.5
        feedback.append(f"Summary is slightly brief ({wc} words); aim for 35–80 words with concrete domain focus.")
    else:
        score += 1.5
        feedback.append(f"Summary is somewhat lengthy ({wc} words); trim to 35–85 words for faster scanning.")

    lowered = summary_text.lower()
    role_tokens = [t for t in job_match.target_role_title.lower().split() if len(t) > 2]
    matched_skills_in_summary = [
        s for s in job_match.matched_technical_skills if s.lower() in lowered
    ]
    if matched_skills_in_summary or any(tok in lowered for tok in role_tokens):
        score += 2.5
        feedback.append("Summary aligns well with the target role and key technical terms.")
    else:
        feedback.append(f"Incorporate target role terminology (e.g., {job_match.target_role_title}) and 2–3 core skills into the summary.")

    if re.search(r"\b\d+\+?\s*(?:years?|yrs?)\b|\b\d+%", lowered):
        score += 1.5
        feedback.append("Includes quantified experience or measurable impact.")
    else:
        feedback.append("Consider mentioning years of experience or a standout measurable achievement.")

    score = round(min(10.0, score), 1)
    status = "strong" if score >= 8.0 else ("moderate" if score >= 5.0 else "needs_work")
    redacted_summary = EMAIL_RE.sub("[email]", summary_text)
    redacted_summary = PHONE_RE.sub("[phone]", redacted_summary)
    excerpt = redacted_summary[:280] + ("..." if len(redacted_summary) > 280 else "")

    return SummaryEvaluation(
        present=True,
        score=score,
        max_score=10.0,
        word_count=wc,
        status=status,
        feedback=feedback,
        excerpt=excerpt,
    )


def analyze_resume_quality(
    parsed: ParsedResume,
    preprocessed: PreprocessedResume,
) -> ResumeQualityReport:
    """Assess structural completeness, impact indicators, and formatting readability."""
    sections = set(preprocessed.detected_sections)
    wc = preprocessed.word_count
    warnings = list(parsed.warnings)

    if wc < 180:
        readability = "Too Short"
        warnings.append(f"Word count is low ({wc} words); expand experience and project impact details.")
    elif wc > 1100:
        readability = "Dense"
        warnings.append(f"Word count is high ({wc} words); consider tightening bullets for 1–2 page scannability.")
    else:
        readability = "Balanced"

    if preprocessed.bullet_count < 3:
        warnings.append("Few bullet points detected; use concise action-oriented bullets under Experience and Projects.")

    return ResumeQualityReport(
        word_count=wc,
        bullet_count=preprocessed.bullet_count,
        quantified_metrics_count=preprocessed.quantified_metrics_count,
        action_verbs_count=len(preprocessed.action_verbs_found),
        experience_detected="experience" in sections,
        education_detected="education" in sections,
        skills_section_detected="skills" in sections,
        projects_detected="projects" in sections,
        summary_detected="summary" in sections,
        certifications_detected="certifications" in sections,
        contact_completeness=preprocessed.contact_signals,
        readability_status=readability,
        warnings=warnings,
    )


def _grade_from_score(score: float) -> str:
    if score >= 90:
        return "A+"
    if score >= 82:
        return "A"
    if score >= 74:
        return "B+"
    if score >= 65:
        return "B"
    if score >= 52:
        return "C"
    return "Needs Improvement"


def calculate_ats_score(
    parsed: ParsedResume,
    preprocessed: PreprocessedResume,
    skills: ExtractedSkills,
    job_match: JobMatchResult,
) -> ATSScoreResult:
    """Calculate a transparent 100-point estimated ATS compatibility score."""
    quality = analyze_resume_quality(parsed, preprocessed)
    summary_eval = evaluate_professional_summary(preprocessed, job_match)

    # Criterion 1: Section Completeness & Contact Signals (25 pts)
    section_pts = 0.0
    if quality.contact_completeness.get("has_email"):
        section_pts += 3.0
    if quality.contact_completeness.get("has_phone"):
        section_pts += 2.0
    if quality.contact_completeness.get("has_profile_link"):
        section_pts += 2.0
    if quality.experience_detected:
        section_pts += 6.0
    if quality.education_detected:
        section_pts += 5.0
    if quality.skills_section_detected or len(skills.technical_skills) >= 5:
        section_pts += 4.0
    if quality.projects_detected:
        section_pts += 3.0
    section_pts = round(min(25.0, section_pts), 1)

    # Criterion 2: Target Role & Keyword Alignment (30 pts)
    alignment_pts = round(min(30.0, (job_match.overall_match_score / 100.0) * 30.0), 1)

    # Criterion 3: Impact, Action Verbs & Bullet Quality (20 pts)
    impact_pts = 0.0
    impact_pts += min(8.0, quality.quantified_metrics_count * 1.6)
    impact_pts += min(6.0, quality.action_verbs_count * 0.8)
    impact_pts += min(6.0, quality.bullet_count * 0.75)
    impact_pts = round(min(20.0, impact_pts), 1)

    # Criterion 4: Professional Summary Quality (10 pts)
    summary_pts = round(summary_eval.score, 1)

    # Criterion 5: Formatting, Length & Parseability (15 pts)
    format_pts = 5.0  # Baseline for clean PDF/DOCX extraction
    wc = quality.word_count
    if 280 <= wc <= 950:
        format_pts += 5.0
    elif 180 <= wc < 280 or 950 < wc <= 1250:
        format_pts += 3.0
    else:
        format_pts += 1.0

    if parsed.page_count <= 2:
        format_pts += 3.0
    elif parsed.page_count == 3:
        format_pts += 2.0
    else:
        format_pts += 0.5

    # Penalize excessive weird symbol density
    non_ascii_ratio = sum(1 for ch in preprocessed.cleaned_text if ord(ch) > 127) / max(1, len(preprocessed.cleaned_text))
    if non_ascii_ratio < 0.03 and not parsed.warnings:
        format_pts += 2.0
    elif non_ascii_ratio < 0.08:
        format_pts += 1.0
    format_pts = round(min(15.0, format_pts), 1)

    total = round(min(100.0, section_pts + alignment_pts + impact_pts + summary_pts + format_pts), 1)

    def _status(earned: float, max_pts: float) -> str:
        ratio = earned / max_pts if max_pts else 0
        if ratio >= 0.78:
            return "strong"
        if ratio >= 0.52:
            return "moderate"
        return "needs_work"

    criteria = [
        {
            "name": "Section & Contact Completeness",
            "earned": section_pts,
            "max": 25.0,
            "percentage": round((section_pts / 25.0) * 100.0, 1),
            "status": _status(section_pts, 25.0),
            "detail": (
                f"Detected sections: {', '.join(s.title() for s in preprocessed.detected_sections) or 'None'}. "
                f"Email: {'Yes' if quality.contact_completeness.get('has_email') else 'No'}, "
                f"Phone: {'Yes' if quality.contact_completeness.get('has_phone') else 'No'}, "
                f"Profile URL: {'Yes' if quality.contact_completeness.get('has_profile_link') else 'No'}."
            ),
        },
        {
            "name": "Keyword & Role Alignment",
            "earned": alignment_pts,
            "max": 30.0,
            "percentage": round((alignment_pts / 30.0) * 100.0, 1),
            "status": _status(alignment_pts, 30.0),
            "detail": (
                f"Overall role match {job_match.overall_match_score}% "
                f"(Skills match {job_match.skill_match_score}%, TF-IDF similarity {job_match.tfidf_cosine_similarity}%)."
            ),
        },
        {
            "name": "Quantified Impact & Action Verbs",
            "earned": impact_pts,
            "max": 20.0,
            "percentage": round((impact_pts / 20.0) * 100.0, 1),
            "status": _status(impact_pts, 20.0),
            "detail": (
                f"Found {quality.quantified_metrics_count} quantified metrics, "
                f"{quality.action_verbs_count} distinct action verbs, and {quality.bullet_count} bullet lines."
            ),
        },
        {
            "name": "Professional Summary Quality",
            "earned": summary_pts,
            "max": 10.0,
            "percentage": round((summary_pts / 10.0) * 100.0, 1),
            "status": summary_eval.status if summary_eval.present else "needs_work",
            "detail": summary_eval.feedback[0] if summary_eval.feedback else "Summary evaluation completed.",
        },
        {
            "name": "Formatting & Parseability",
            "earned": format_pts,
            "max": 15.0,
            "percentage": round((format_pts / 15.0) * 100.0, 1),
            "status": _status(format_pts, 15.0),
            "detail": (
                f"{parsed.file_type} parsed cleanly across {parsed.page_count} page(s), "
                f"{quality.word_count} words ({quality.readability_status})."
            ),
        },
    ]

    return ATSScoreResult(
        total_score=total,
        grade=_grade_from_score(total),
        disclaimer=ATS_DISCLAIMER,
        criteria=criteria,
        summary_evaluation=summary_eval,
        quality_report=quality,
    )
