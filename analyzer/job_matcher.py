"""TF-IDF + Cosine Similarity job matching and skills gap analysis."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from analyzer.role_profiles import TARGET_ROLES
from analyzer.skill_extractor import ExtractedSkills, extract_skills, get_skill_category
from analyzer.text_preprocessing import PreprocessedResume, preprocess_for_tfidf


@dataclass
class JobMatchResult:
    """Comprehensive resume-to-job matching and skills gap breakdown."""

    target_role_id: str
    target_role_title: str
    has_custom_jd: bool
    effective_jd_preview: str
    overall_match_score: float
    tfidf_cosine_similarity: float
    skill_match_score: float
    keyword_coverage_score: float
    matched_technical_skills: list[str] = field(default_factory=list)
    missing_core_skills: list[str] = field(default_factory=list)
    missing_secondary_skills: list[str] = field(default_factory=list)
    matched_soft_skills: list[str] = field(default_factory=list)
    missing_soft_skills: list[str] = field(default_factory=list)
    extra_resume_skills: list[str] = field(default_factory=list)
    matched_keywords: list[str] = field(default_factory=list)
    missing_keywords: list[str] = field(default_factory=list)
    category_gap_breakdown: dict[str, dict[str, Any]] = field(default_factory=dict)


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


_GENERIC_JD_TERMS = frozenset({
    "seek", "hire", "looking", "candidate", "responsibilities", "required",
    "preferred", "experience", "strong", "ability", "work", "build", "apply",
    "include", "including", "role", "team", "use", "using", "need", "plus",
    "year", "years", "must", "good", "great", "skill", "skills",
})


def _extract_jd_keywords(jd_text: str, role_profile: dict[str, Any], jd_preprocessed: str) -> list[str]:
    """Combine curated role keywords with high-value JD terms via local TF-IDF."""
    candidates: list[str] = [kw.lower() for kw in role_profile.get("keywords", [])]
    if jd_preprocessed.strip():
        vec = TfidfVectorizer(ngram_range=(1, 2), max_features=35)
        try:
            matrix = vec.fit_transform([jd_preprocessed])
            names = vec.get_feature_names_out()
            scores = matrix.toarray()[0]
            ranked = sorted(zip(names, scores), key=lambda x: -x[1])
            for term, _ in ranked[:18]:
                clean_term = term.replace("_", " ").strip()
                parts = clean_term.split()
                if (
                    len(clean_term) >= 4
                    and not clean_term.isdigit()
                    and not any(p in _GENERIC_JD_TERMS for p in parts)
                ):
                    candidates.append(clean_term)
        except ValueError:
            pass

    return _dedupe_preserve_order(candidates)[:16]


def match_resume_to_job(
    preprocessed_resume: PreprocessedResume,
    resume_skills: ExtractedSkills,
    role_profile: dict[str, Any],
    custom_job_description: str | None = None,
    model_name: str = "en_core_web_sm",
) -> JobMatchResult:
    """Compute TF-IDF cosine similarity, skill match, and detailed skills gap analysis."""
    custom_jd = (custom_job_description or "").strip()
    has_custom_jd = bool(custom_jd)

    if has_custom_jd:
        jd_skills = extract_skills(custom_jd, model_name=model_name)
        if len(jd_skills.technical_skills) >= 3:
            effective_jd = custom_jd
            core_target = jd_skills.technical_skills
            secondary_target = [
                s for s in role_profile.get("core_skills", []) if s not in core_target
            ][:6]
        else:
            # Short custom JD: enrich with role baseline so TF-IDF & skill expectations stay meaningful
            effective_jd = f"{custom_jd}\n\n{role_profile['sample_job_description']}"
            core_target = _dedupe_preserve_order(
                jd_skills.technical_skills + list(role_profile.get("core_skills", []))
            )
            secondary_target = [
                s for s in role_profile.get("secondary_skills", []) if s not in core_target
            ]
        soft_target = _dedupe_preserve_order(
            jd_skills.soft_skills + [s for s in role_profile.get("soft_skills", []) if s not in jd_skills.soft_skills]
        )[:8]
    else:
        effective_jd = role_profile["sample_job_description"]
        core_target = list(role_profile.get("core_skills", []))
        secondary_target = list(role_profile.get("secondary_skills", []))
        soft_target = list(role_profile.get("soft_skills", []))

    jd_preprocessed = preprocess_for_tfidf(effective_jd, model_name=model_name)
    resume_preprocessed = preprocessed_resume.tfidf_text

    # 1. TF-IDF + Cosine Similarity using multi-role reference corpus for realistic IDF weights
    tfidf_score = 0.0
    if resume_preprocessed.strip() and jd_preprocessed.strip():
        reference_corpus = [
            preprocess_for_tfidf(r["sample_job_description"], model_name=model_name)
            for r in TARGET_ROLES.values()
        ]
        vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=1,
            max_features=6000,
            sublinear_tf=True,
        )
        try:
            corpus = [resume_preprocessed, jd_preprocessed] + [c for c in reference_corpus if c.strip()]
            tfidf_matrix = vectorizer.fit_transform(corpus)
            sim = float(cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0])
            tfidf_score = round(max(0.0, min(100.0, sim * 100.0)), 1)
        except ValueError:
            tfidf_score = 0.0

    # 2. Skill comparison
    resume_tech_set = set(resume_skills.technical_skills)
    resume_soft_set = set(resume_skills.soft_skills)

    matched_core = [s for s in core_target if s in resume_tech_set]
    missing_core = [s for s in core_target if s not in resume_tech_set]

    matched_secondary = [s for s in secondary_target if s in resume_tech_set]
    missing_secondary = [s for s in secondary_target if s not in resume_tech_set]

    matched_soft = [s for s in soft_target if s in resume_soft_set]
    missing_soft = [s for s in soft_target if s not in resume_soft_set]

    all_target_tech = set(core_target) | set(secondary_target)
    matched_technical = _dedupe_preserve_order(matched_core + matched_secondary)
    extra_resume_skills = [s for s in resume_skills.technical_skills if s not in all_target_tech]

    earned_weight = (
        len(matched_core) * 2.0
        + len(matched_secondary) * 1.0
        + len(matched_soft) * 0.75
    )
    total_weight = (
        len(core_target) * 2.0
        + len(secondary_target) * 1.0
        + len(soft_target) * 0.75
    )
    skill_match_score = round((earned_weight / total_weight) * 100.0, 1) if total_weight > 0 else 0.0

    # 3. Keyword coverage
    jd_keywords = _extract_jd_keywords(effective_jd, role_profile, jd_preprocessed)
    resume_lower = preprocessed_resume.cleaned_text.lower()
    resume_tfidf_tokens = set(resume_preprocessed.split())

    matched_keywords: list[str] = []
    missing_keywords: list[str] = []
    for kw in jd_keywords:
        kw_pattern = rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])"
        if re.search(kw_pattern, resume_lower) or kw.replace(" ", "") in resume_tfidf_tokens or kw in resume_preprocessed:
            matched_keywords.append(kw)
        else:
            missing_keywords.append(kw)

    keyword_coverage_score = (
        round((len(matched_keywords) / len(jd_keywords)) * 100.0, 1) if jd_keywords else 0.0
    )

    # 4. Overall composite match score
    # Scale TF-IDF similarity gently because raw TF-IDF cosine across long resumes vs concise JDs
    # commonly peaks around 0.45-0.75 even for strong matches.
    normalized_tfidf = min(100.0, round(tfidf_score * 1.35, 1))
    overall_match_score = round(
        0.52 * skill_match_score + 0.33 * normalized_tfidf + 0.15 * keyword_coverage_score,
        1,
    )
    overall_match_score = max(0.0, min(100.0, overall_match_score))

    # 5. Category breakdown for Skills Gap Dashboard
    category_gap_breakdown: dict[str, dict[str, Any]] = {}
    all_target_for_gap = _dedupe_preserve_order(core_target + secondary_target)
    for skill in all_target_for_gap:
        cat = get_skill_category(skill)
        entry = category_gap_breakdown.setdefault(
            cat, {"matched": [], "missing": [], "total": 0, "coverage_pct": 0.0}
        )
        entry["total"] += 1
        if skill in resume_tech_set:
            entry["matched"].append(skill)
        else:
            entry["missing"].append(skill)

    if soft_target:
        category_gap_breakdown["Soft Skills"] = {
            "matched": matched_soft,
            "missing": missing_soft,
            "total": len(soft_target),
            "coverage_pct": 0.0,
        }

    for cat, entry in category_gap_breakdown.items():
        total = entry["total"]
        entry["coverage_pct"] = round((len(entry["matched"]) / total) * 100.0, 1) if total > 0 else 0.0

    preview = effective_jd[:320].strip() + ("..." if len(effective_jd) > 320 else "")

    return JobMatchResult(
        target_role_id=role_profile["id"],
        target_role_title=role_profile["title"],
        has_custom_jd=has_custom_jd,
        effective_jd_preview=preview,
        overall_match_score=overall_match_score,
        tfidf_cosine_similarity=tfidf_score,
        skill_match_score=skill_match_score,
        keyword_coverage_score=keyword_coverage_score,
        matched_technical_skills=matched_technical,
        missing_core_skills=missing_core,
        missing_secondary_skills=missing_secondary,
        matched_soft_skills=matched_soft,
        missing_soft_skills=missing_soft,
        extra_resume_skills=extra_resume_skills,
        matched_keywords=matched_keywords,
        missing_keywords=missing_keywords,
        category_gap_breakdown=category_gap_breakdown,
    )
