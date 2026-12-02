"""Local text preprocessing, spaCy NLP tokenization, and resume section detection."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import spacy
from spacy.language import Language

# Preserve key technical symbols while cleaning noise
TECH_TOKEN_REPLACEMENTS = {
    "c++": "cpp_lang",
    "c#": "csharp_lang",
    ".net": "dotnet_framework",
    "asp.net": "aspnet_framework",
    "node.js": "nodejs",
    "next.js": "nextjs",
    "vue.js": "vuejs",
    "react.js": "reactjs",
    "express.js": "expressjs",
    "scikit-learn": "scikitlearn",
    "ci/cd": "cicd",
    "a/b testing": "ab_testing",
    "power bi": "powerbi",
}

SECTION_PATTERNS: dict[str, list[str]] = {
    "summary": [
        r"professional\s+summary",
        r"executive\s+summary",
        r"career\s+summary",
        r"summary",
        r"profile",
        r"about\s+me",
        r"objective",
        r"career\s+objective",
    ],
    "experience": [
        r"work\s+experience",
        r"professional\s+experience",
        r"employment\s+history",
        r"relevant\s+experience",
        r"experience",
        r"internships?",
        r"career\s+history",
    ],
    "education": [
        r"education",
        r"academic\s+background",
        r"educational\s+qualifications?",
        r"academics",
        r"degrees?",
    ],
    "skills": [
        r"technical\s+skills",
        r"core\s+skills",
        r"skills\s*&?\s*competencies",
        r"core\s+competencies",
        r"skills",
        r"technologies",
        r"tech\s+stack",
    ],
    "projects": [
        r"projects?",
        r"key\s+projects",
        r"personal\s+projects",
        r"academic\s+projects",
        r"selected\s+projects",
    ],
    "certifications": [
        r"certifications?",
        r"licenses?\s*&?\s*certifications?",
        r"awards?\s*&?\s*certifications?",
        r"courses?",
    ],
}

ACTION_VERBS = frozenset({
    "accelerated", "achieved", "architected", "automated", "built", "collaborated",
    "configured", "created", "decreased", "delivered", "deployed", "designed",
    "developed", "devised", "engineered", "enhanced", "established", "evaluated",
    "executed", "expanded", "facilitated", "implemented", "improved", "increased",
    "integrated", "launched", "led", "maintained", "managed", "migrated",
    "modeled", "monitored", "optimized", "orchestrated", "pioneered", "predicted",
    "reduced", "refactored", "researched", "resolved", "scaled", "spearheaded",
    "streamlined", "tested", "trained", "transformed", "validated",
})

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}")
URL_RE = re.compile(r"(?:https?://)?(?:www\.)?(?:linkedin\.com|github\.com|gitlab\.com|portfolio)[^\s,;]*", re.IGNORECASE)
QUANTIFIED_METRIC_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?%|\$\s?\d+(?:[.,]\d+)?[kKmMbB]?|\b\d+(?:\.\d+)?\s*(?:x|ms|s|sec|mins?|hrs?|hours?|days?|users|requests|rps|queries|tb|gb|mb|models|pipelines|projects)\b|\b\d{1,3}(?:,\d{3})+\b)",
    re.IGNORECASE,
)


@dataclass
class PreprocessedResume:
    """Structured output of resume text preprocessing and section analysis."""

    raw_text: str
    cleaned_text: str
    tfidf_text: str
    word_count: int
    sentence_count: int
    line_count: int
    bullet_count: int
    sections: dict[str, str] = field(default_factory=dict)
    detected_sections: list[str] = field(default_factory=list)
    contact_signals: dict[str, bool] = field(default_factory=dict)
    quantified_metrics_count: int = 0
    action_verbs_found: list[str] = field(default_factory=list)
    nlp_engine: str = "spacy"


@lru_cache(maxsize=2)
def load_spacy_model(model_name: str = "en_core_web_sm") -> tuple[Language, str]:
    """Load local spaCy model with a deterministic offline fallback."""
    try:
        nlp = spacy.load(model_name, disable=["ner"])
        return nlp, f"spacy:{model_name}"
    except OSError:
        nlp = spacy.blank("en")
        if "sentencizer" not in nlp.pipe_names:
            nlp.add_pipe("sentencizer")
        return nlp, "spacy:blank-en"


def clean_text(text: str) -> str:
    """Normalize whitespace, line endings, and bullet characters cleanly."""
    if not text:
        return ""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", " ")
    # Normalize common bullet glyphs to '- '
    normalized = re.sub(r"^[\s]*[•●▪◦‣⁃–—*]+[\s]*", "- ", normalized, flags=re.MULTILINE)
    # Collapse repeated spaces/tabs inside lines while preserving line breaks
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in normalized.split("\n")]
    # Collapse 3+ consecutive empty lines into 2
    cleaned_lines: list[str] = []
    empty_run = 0
    for line in lines:
        if not line:
            empty_run += 1
            if empty_run <= 1:
                cleaned_lines.append("")
        else:
            empty_run = 0
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip()


def preprocess_for_tfidf(text: str, model_name: str = "en_core_web_sm") -> str:
    """Preprocess text using spaCy lemmatization and stopword filtering for TF-IDF."""
    if not text or not text.strip():
        return ""
    lowered = clean_text(text).lower()
    for src, target in TECH_TOKEN_REPLACEMENTS.items():
        lowered = re.sub(rf"(?<![a-z0-9]){re.escape(src)}(?![a-z0-9])", f" {target} ", lowered)

    nlp, _ = load_spacy_model(model_name)
    # Cap text passed into spaCy doc to avoid excessive memory usage
    doc = nlp(lowered[:150_000])
    tokens: list[str] = []
    for token in doc:
        if token.is_space or token.is_punct or token.is_stop:
            continue
        lemma = token.lemma_.strip() if token.lemma_ else token.text.strip()
        if not lemma:
            lemma = token.text.strip()
        if len(lemma) < 2 and lemma not in {"r", "c"}:
            continue
        if re.fullmatch(r"[\d\W_]+", lemma):
            continue
        tokens.append(lemma)
    return " ".join(tokens)


def _match_section_heading(line: str) -> str | None:
    """Return canonical section name if a line is a section heading, else None."""
    stripped = line.strip().strip(":").strip("-").strip("|").strip()
    if not stripped or len(stripped) > 55 or len(stripped.split()) > 6:
        return None
    # Headings typically don't contain full sentences with periods
    if "." in stripped and not stripped.lower().endswith("."):
        return None
    lower = stripped.rstrip(".").lower()
    for section_name, patterns in SECTION_PATTERNS.items():
        for pattern in patterns:
            if re.fullmatch(pattern, lower):
                return section_name
    return None


def extract_sections(cleaned_text: str) -> dict[str, str]:
    """Segment a resume into standard logical sections using heading detection."""
    sections: dict[str, list[str]] = {}
    current_section = "header"
    sections[current_section] = []

    for line in cleaned_text.split("\n"):
        matched = _match_section_heading(line)
        if matched:
            current_section = matched
            sections.setdefault(current_section, [])
            continue
        # Handle inline headings like "Skills: Python, SQL, Docker"
        inline_match = re.match(
            r"^(summary|professional summary|experience|education|skills|technical skills|projects|certifications)\s*:\s*(.+)$",
            line.strip(),
            flags=re.IGNORECASE,
        )
        if inline_match:
            raw_heading = inline_match.group(1).lower()
            remainder = inline_match.group(2).strip()
            mapped = _match_section_heading(raw_heading) or current_section
            current_section = mapped
            sections.setdefault(current_section, [])
            if remainder:
                sections[current_section].append(remainder)
            continue

        sections.setdefault(current_section, []).append(line)

    result: dict[str, str] = {}
    for key, lines in sections.items():
        content = "\n".join(line for line in lines if line.strip()).strip()
        if content:
            result[key] = content

    # Fallback heuristic: if no explicit Education/Experience heading found, look for strong inline cues
    lowered_all = cleaned_text.lower()
    if "education" not in result and re.search(
        r"\b(bachelor|master|b\.?tech|m\.?tech|b\.?sc|m\.?sc|b\.?e\.?|ph\.?d|university|college|gpa)\b",
        lowered_all,
    ):
        edu_lines = [
            ln for ln in cleaned_text.split("\n")
            if re.search(r"\b(bachelor|master|b\.?tech|m\.?tech|b\.?sc|m\.?sc|b\.?e\.?|ph\.?d|university|college|gpa)\b", ln, re.IGNORECASE)
        ]
        if edu_lines:
            result["education"] = "\n".join(edu_lines)

    if "experience" not in result:
        edu_text = result.get("education", "")
        summary_text = result.get("summary", "")
        date_range_re = re.compile(
            r"\b(?:19|20)\d{2}\s*[-–—]\s*(?:(?:19|20)\d{2}|present|current)\b",
            re.IGNORECASE,
        )
        role_context_re = re.compile(
            r"\b(?:software engineer|developer|analyst|intern|data scientist|devops|architect|consultant)\b",
            re.IGNORECASE,
        )
        exp_lines = [
            ln
            for ln in cleaned_text.split("\n")
            if ln.strip()
            and ln not in edu_text
            and ln not in summary_text
            and date_range_re.search(ln)
            and (role_context_re.search(ln) or " - " in ln or " — " in ln or "|" in ln)
        ]
        if exp_lines:
            result["experience"] = "\n".join(exp_lines)

    return result


def analyze_preprocessed_text(raw_text: str, model_name: str = "en_core_web_sm") -> PreprocessedResume:
    """Run full local text preprocessing and structural signal extraction on resume text."""
    cleaned = clean_text(raw_text)
    nlp, engine_name = load_spacy_model(model_name)
    doc = nlp(cleaned[:150_000])

    words = [tok.text for tok in doc if not tok.is_space and not tok.is_punct]
    word_count = len(words)
    sentences = [s for s in doc.sents if s.text.strip()] if doc.has_annotation("SENT_START") else cleaned.split("\n")
    sentence_count = max(1, len(sentences)) if cleaned else 0
    lines = [ln for ln in cleaned.split("\n") if ln.strip()]
    bullet_count = sum(1 for ln in lines if ln.lstrip().startswith("- "))

    sections = extract_sections(cleaned)
    detected_sections = [
        name for name in ("summary", "experience", "education", "skills", "projects", "certifications")
        if name in sections
    ]

    contact_signals = {
        "has_email": bool(EMAIL_RE.search(cleaned)),
        "has_phone": bool(PHONE_RE.search(cleaned)),
        "has_profile_link": bool(URL_RE.search(cleaned)),
    }

    quantified_metrics = QUANTIFIED_METRIC_RE.findall(cleaned)
    lowered_words = {tok.lemma_.lower() if tok.lemma_ else tok.text.lower() for tok in doc if tok.is_alpha}
    raw_lower_words = {tok.text.lower() for tok in doc if tok.is_alpha}
    action_verbs_found = sorted((lowered_words | raw_lower_words) & ACTION_VERBS)

    tfidf_text = preprocess_for_tfidf(cleaned, model_name=model_name)

    return PreprocessedResume(
        raw_text=raw_text,
        cleaned_text=cleaned,
        tfidf_text=tfidf_text,
        word_count=word_count,
        sentence_count=sentence_count,
        line_count=len(lines),
        bullet_count=bullet_count,
        sections=sections,
        detected_sections=detected_sections,
        contact_signals=contact_signals,
        quantified_metrics_count=len(quantified_metrics),
        action_verbs_found=action_verbs_found,
        nlp_engine=engine_name,
    )
