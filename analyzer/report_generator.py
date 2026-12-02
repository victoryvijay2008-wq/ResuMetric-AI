"""Downloadable local analysis report generator (PDF via PyMuPDF, Markdown, and JSON)."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path
from typing import Any

import pymupdf


def _safe_report_path(reports_dir: Path, filename: str) -> Path:
    """Resolve report path strictly inside reports_dir to prevent path traversal."""
    reports_root = reports_dir.resolve()
    reports_root.mkdir(parents=True, exist_ok=True)
    candidate = (reports_root / Path(filename).name).resolve()
    if reports_root not in candidate.parents:
        raise ValueError("Invalid report output path.")
    return candidate


def generate_markdown_report(analysis: dict[str, Any], analysis_id: int | None = None) -> str:
    """Format an analysis dictionary as a readable Markdown report."""
    doc = analysis.get("document", {})
    match = analysis.get("job_match", {})
    ats = analysis.get("ats", {})
    skills = analysis.get("skills", {})
    sections = analysis.get("sections", {})
    recs = analysis.get("recommendations", {})
    summary_eval = ats.get("summary_evaluation", {})

    lines: list[str] = [
        f"# AI Resume Analysis Report{f' (#{analysis_id})' if analysis_id else ''}",
        "",
        f"- **File:** {doc.get('file_name', 'Resume')} ({doc.get('file_type', 'N/A')}, {doc.get('page_count', 1)} page(s), {doc.get('word_count', 0)} words)",
        f"- **Target Role:** {match.get('target_role_title', 'N/A')}",
        f"- **Custom Job Description Used:** {'Yes' if match.get('has_custom_jd') else 'No (Role Baseline)'}",
        f"- **NLP Engine:** {doc.get('nlp_engine', 'local')}",
        "",
        "## Score Overview",
        f"- **Estimated ATS Compatibility Score:** {ats.get('total_score', 0)} / 100 (Grade: {ats.get('grade', 'N/A')})",
        f"- **Overall Role Match Score:** {match.get('overall_match_score', 0)}%",
        f"- **TF-IDF Cosine Similarity:** {match.get('tfidf_cosine_similarity', 0)}%",
        f"- **Weighted Skill Match:** {match.get('skill_match_score', 0)}%",
        "",
        f"> **Disclaimer:** {ats.get('disclaimer', '')}",
        "",
        "## ATS Scoring Criteria Breakdown",
    ]
    for c in ats.get("criteria", []):
        lines.append(f"- **{c['name']}:** {c['earned']} / {c['max']} ({c['percentage']}%) — {c['detail']}")

    lines.extend([
        "",
        "## Sections Detected",
        f"- Detected: {', '.join(s.title() for s in sections.get('detected', [])) or 'None'}",
        f"- Experience Detected: {'Yes' if sections.get('experience_detected') else 'No'} | Education Detected: {'Yes' if sections.get('education_detected') else 'No'}",
        "",
        "## Professional Summary Evaluation",
        f"- Status: {summary_eval.get('status', 'N/A').replace('_', ' ').title()} ({summary_eval.get('score', 0)} / {summary_eval.get('max_score', 10)})",
    ])
    for fb in summary_eval.get("feedback", []):
        lines.append(f"  - {fb}")

    lines.extend([
        "",
        "## Skills Analysis",
        f"- **Technical Skills Detected ({len(skills.get('technical', []))}):** {', '.join(skills.get('technical', [])) or 'None'}",
        f"- **Soft Skills Detected ({len(skills.get('soft', []))}):** {', '.join(skills.get('soft', [])) or 'None'}",
        f"- **Matched Target Skills:** {', '.join(match.get('matched_technical_skills', [])) or 'None'}",
        f"- **Missing Core Skills:** {', '.join(match.get('missing_core_skills', [])) or 'None'}",
        f"- **Missing Secondary Skills:** {', '.join(match.get('missing_secondary_skills', [])) or 'None'}",
        "",
        "## Improvement Recommendations",
    ])
    for item in recs.get("improvements", []):
        lines.append(f"- **[{item['priority']}] {item['title']}:** {item['detail']}")

    lines.extend(["", "## Keyword Optimization Suggestions"])
    for kw in recs.get("keywords", []):
        lines.append(f"- **{kw['keyword']}** ({kw['type']} — *{kw['placement']}*): {kw['suggestion']}")

    lines.extend(["", "## Recommended Projects to Close Skill Gaps"])
    for proj in recs.get("projects", []):
        missing = ", ".join(proj.get("addresses_missing_skills", [])) or "Portfolio Polish"
        lines.append(f"- **{proj['title']}** ({proj['difficulty']}) — Covers: {missing}")
        lines.append(f"  - {proj['description']}")
        lines.append(f"  - Resume Tip: {proj['resume_bullet_tip']}")

    return "\n".join(lines) + "\n"


def _build_pdf_document(analysis: dict[str, Any], analysis_id: int | None = None) -> pymupdf.Document:
    """Build an in-memory PyMuPDF report document."""
    doc_info = analysis.get("document", {})
    match = analysis.get("job_match", {})
    ats = analysis.get("ats", {})
    skills = analysis.get("skills", {})
    recs = analysis.get("recommendations", {})

    pdf = pymupdf.open()
    page_w, page_h = 595, 842  # A4
    margin_x = 42
    usable_w = page_w - 2 * margin_x
    page = pdf.new_page(width=page_w, height=page_h)
    y = 46.0

    def ensure_space(needed: float) -> None:
        nonlocal page, y
        if y + needed > page_h - 42:
            page = pdf.new_page(width=page_w, height=page_h)
            y = 44.0

    def draw_heading(text: str) -> None:
        nonlocal y
        ensure_space(28)
        y += 6
        page.draw_line((margin_x, y + 15), (page_w - margin_x, y + 15), color=(0.22, 0.74, 0.97), width=1.1)
        page.insert_text((margin_x, y + 11), text, fontsize=12.5, fontname="helv", color=(0.06, 0.14, 0.30))
        y += 24

    def draw_wrapped(text: str, fontsize: float = 9.5, indent: float = 0.0, color: tuple[float, float, float] = (0.16, 0.20, 0.27)) -> None:
        nonlocal y
        chars_per_line = max(40, int((usable_w - indent) / (fontsize * 0.50)))
        for paragraph in text.split("\n"):
            wrapped_lines = textwrap.wrap(paragraph, width=chars_per_line) or [""]
            for line in wrapped_lines:
                ensure_space(fontsize + 5)
                page.insert_text((margin_x + indent, y), line, fontsize=fontsize, fontname="helv", color=color)
                y += fontsize + 4.2

    # Header banner
    page.draw_rect(pymupdf.Rect(0, 0, page_w, 84), color=None, fill=(0.05, 0.10, 0.22))
    title = f"ResuMetric AI — Resume Analysis Report{f' #{analysis_id}' if analysis_id else ''}"
    page.insert_text((margin_x, 34), title, fontsize=15.5, fontname="helv", color=(1, 1, 1))
    subtitle = (
        f"File: {doc_info.get('file_name', 'Resume')}  |  Role: {match.get('target_role_title', 'N/A')}  |  "
        f"Words: {doc_info.get('word_count', 0)}"
    )
    page.insert_text((margin_x, 56), subtitle[:95], fontsize=9.5, fontname="helv", color=(0.65, 0.87, 0.98))
    y = 104.0

    # KPI Summary boxes
    kpis = [
        ("Estimated ATS Score", f"{ats.get('total_score', 0)}/100 ({ats.get('grade', 'N/A')})"),
        ("Role Match Score", f"{match.get('overall_match_score', 0)}%"),
        ("TF-IDF Similarity", f"{match.get('tfidf_cosine_similarity', 0)}%"),
        ("Skill Match", f"{match.get('skill_match_score', 0)}%"),
    ]
    box_w = (usable_w - 18) / 4
    for idx, (label, val) in enumerate(kpis):
        x0 = margin_x + idx * (box_w + 6)
        rect = pymupdf.Rect(x0, y, x0 + box_w, y + 48)
        page.draw_rect(rect, color=(0.78, 0.85, 0.94), fill=(0.95, 0.97, 1.0), width=0.8)
        page.insert_text((x0 + 8, y + 17), label, fontsize=8, fontname="helv", color=(0.35, 0.42, 0.54))
        page.insert_text((x0 + 8, y + 36), val, fontsize=11.5, fontname="helv", color=(0.05, 0.12, 0.26))
    y += 62.0

    draw_wrapped(f"Note: {ats.get('disclaimer', '')}", fontsize=8.3, color=(0.35, 0.40, 0.48))

    draw_heading("ATS Scoring Criteria Breakdown")
    for c in ats.get("criteria", []):
        draw_wrapped(
            f"- {c['name']}: {c['earned']} / {c['max']} ({c['percentage']}%) — {c['detail']}",
            fontsize=9.2,
            indent=4,
        )

    draw_heading("Skills Extraction & Gap Summary")
    draw_wrapped(f"Matched Technical Skills: {', '.join(match.get('matched_technical_skills', [])) or 'None'}", fontsize=9.2)
    draw_wrapped(f"Missing Core Skills: {', '.join(match.get('missing_core_skills', [])) or 'None'}", fontsize=9.2)
    draw_wrapped(f"Missing Secondary Skills: {', '.join(match.get('missing_secondary_skills', [])) or 'None'}", fontsize=9.2)
    draw_wrapped(f"Soft Skills Detected: {', '.join(skills.get('soft', [])) or 'None'}", fontsize=9.2)

    draw_heading("Top Resume Improvement Recommendations")
    for item in recs.get("improvements", [])[:8]:
        draw_wrapped(f"[{item['priority']}] {item['title']}: {item['detail']}", fontsize=9.2, indent=4)

    draw_heading("Keyword Optimization Suggestions")
    for kw in recs.get("keywords", [])[:8]:
        draw_wrapped(f"- {kw['keyword']} ({kw['type']}, place in {kw['placement']}): {kw['suggestion']}", fontsize=9.0, indent=4)

    draw_heading("Recommended Projects for Missing Skills")
    for proj in recs.get("projects", [])[:4]:
        missing_str = ", ".join(proj.get("addresses_missing_skills", [])) or "Portfolio Polish"
        draw_wrapped(f"- {proj['title']} [{proj['difficulty']}] — Addresses: {missing_str}", fontsize=9.4, indent=4)
        draw_wrapped(f"  {proj['description']}", fontsize=8.8, indent=10)

    return pdf


def generate_pdf_bytes(analysis: dict[str, Any], analysis_id: int | None = None) -> bytes:
    """Render PDF report into memory bytes without writing personal data to disk."""
    pdf = _build_pdf_document(analysis, analysis_id=analysis_id)
    try:
        return pdf.tobytes()
    finally:
        pdf.close()


def generate_pdf_report(
    analysis: dict[str, Any],
    reports_dir: Path,
    filename: str,
    analysis_id: int | None = None,
) -> Path:
    """Create a clean, readable local PDF report using PyMuPDF and return its path."""
    out_path = _safe_report_path(reports_dir, filename)
    pdf = _build_pdf_document(analysis, analysis_id=analysis_id)
    try:
        pdf.save(str(out_path))
    finally:
        pdf.close()
    return out_path


def generate_json_report(analysis: dict[str, Any]) -> str:
    """Serialize full analysis payload cleanly as formatted JSON."""
    return json.dumps(analysis, indent=2, ensure_ascii=False)
