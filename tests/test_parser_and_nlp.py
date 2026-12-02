"""Tests for resume parsing, invalid uploads, empty docs, preprocessing, and skill extraction."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pymupdf
import pytest

from analyzer.resume_parser import (
    EmptyResumeError,
    ResumeValidationError,
    parse_resume,
)
from analyzer.skill_extractor import extract_skills
from analyzer.text_preprocessing import analyze_preprocessed_text
from tests.conftest import build_docx_file


def test_parse_valid_pdf(sample_pdf_file: Path):
    parsed = parse_resume(sample_pdf_file, "alex_rivera_resume.pdf")
    assert parsed.file_type == "PDF"
    assert parsed.page_count >= 1
    assert "Alex Rivera" in parsed.text
    assert "PostgreSQL" in parsed.text


def test_parse_valid_docx_including_tables(sample_docx_file: Path):
    parsed = parse_resume(sample_docx_file, "alex_rivera_resume.docx")
    assert parsed.file_type == "DOCX"
    assert "Alex Rivera" in parsed.text
    assert "AWS Certified Developer" in parsed.text


def test_reject_invalid_extension(tmp_path: Path):
    txt_file = tmp_path / "malware.exe"
    txt_file.write_bytes(b"MZ fake exe")
    with pytest.raises(ResumeValidationError):
        parse_resume(txt_file, "malware.exe")


def test_reject_spoofed_pdf_magic_bytes(tmp_path: Path):
    spoof = tmp_path / "fake.pdf"
    spoof.write_text("This is plain text pretending to be a PDF", encoding="utf-8")
    with pytest.raises(ResumeValidationError, match="PDF signature"):
        parse_resume(spoof, "fake.pdf")


def test_reject_spoofed_docx_without_word_xml(tmp_path: Path):
    fake_zip = tmp_path / "fake.docx"
    with zipfile.ZipFile(fake_zip, "w") as zf:
        zf.writestr("hello.txt", "not a docx")
    with pytest.raises(ResumeValidationError, match="word/document.xml"):
        parse_resume(fake_zip, "fake.docx")


def test_reject_empty_zero_byte_file(tmp_path: Path):
    empty = tmp_path / "empty.pdf"
    empty.write_bytes(b"")
    with pytest.raises(EmptyResumeError):
        parse_resume(empty, "empty.pdf")


def test_reject_blank_pdf_no_extractable_text(tmp_path: Path):
    blank_pdf = tmp_path / "blank.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.save(str(blank_pdf))
    doc.close()
    with pytest.raises(EmptyResumeError, match="No extractable text"):
        parse_resume(blank_pdf, "blank.pdf")


def test_reject_blank_docx(tmp_path: Path):
    blank_docx = build_docx_file(tmp_path / "blank.docx", ["   ", ""])
    with pytest.raises(EmptyResumeError):
        parse_resume(blank_docx, "blank.docx")


def test_preprocessing_detects_sections_and_metrics(sample_pdf_file: Path):
    parsed = parse_resume(sample_pdf_file, "resume.pdf")
    prep = analyze_preprocessed_text(parsed.text)
    assert "summary" in prep.detected_sections
    assert "experience" in prep.detected_sections
    assert "education" in prep.detected_sections
    assert "skills" in prep.detected_sections
    assert "projects" in prep.detected_sections
    assert prep.contact_signals["has_email"] is True
    assert prep.contact_signals["has_phone"] is True
    assert prep.contact_signals["has_profile_link"] is True
    assert prep.quantified_metrics_count >= 3
    assert len(prep.action_verbs_found) >= 4
    assert len(prep.tfidf_text) > 50


def test_skill_extraction_aliases_and_special_tokens():
    sample = (
        "Skills: Python, C++, C#, .NET, Node.js, React.js, sklearn, PyTorch, "
        "postgres, k8s, CI/CD, NLP, Power BI. Soft skills: Communication, Agile, Problem-Solving."
    )
    extracted = extract_skills(sample)
    expected_tech = {
        "Python", "C++", "C#", ".NET", "Node.js", "React",
        "Scikit-learn", "PyTorch", "PostgreSQL", "Kubernetes", "CI/CD",
        "Natural Language Processing", "Power BI",
    }
    assert expected_tech.issubset(set(extracted.technical_skills))
    assert {"Communication", "Agile", "Problem Solving"}.issubset(set(extracted.soft_skills))
    assert "AI & Machine Learning" in extracted.skills_by_category
    assert "Soft Skills" in extracted.skills_by_category


def test_reject_malformed_encrypted_and_scanned_pdfs(tmp_path: Path):
    mal_pdf = tmp_path / "malformed.pdf"
    mal_pdf.write_bytes(b"%PDF-1.4\n%%corrupted binary bytes\x00\xff\xfe")
    with pytest.raises(ResumeValidationError) as exc_info:
        parse_resume(mal_pdf, "malformed.pdf")
    assert str(tmp_path) not in str(exc_info.value)

    enc_pdf = tmp_path / "encrypted.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 50), "Locked Resume Python SQL")
    doc.save(str(enc_pdf), encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner1", user_pw="user1")
    doc.close()
    with pytest.raises(ResumeValidationError, match="Password-protected"):
        parse_resume(enc_pdf, "encrypted.pdf")

    src = pymupdf.open()
    sp = src.new_page()
    sp.insert_text((50, 50), "Image only scanned resume")
    img_bytes = sp.get_pixmap().tobytes("png")
    src.close()

    scan_pdf = tmp_path / "scanned.pdf"
    sd = pymupdf.open()
    sdp = sd.new_page()
    sdp.insert_image(sdp.rect, stream=img_bytes)
    sd.save(str(scan_pdf))
    sd.close()
    with pytest.raises(EmptyResumeError, match="scanned image PDF"):
        parse_resume(scan_pdf, "scanned.pdf")


def test_no_false_positive_skills_or_experience_in_student_prose():
    tricky = (
        "Taylor Kim\n"
        "Objective\n"
        "Computer Science student graduating Spring 2026. Seeking Software Engineer internship. "
        "Worked with the rest of the team to express ideas clearly. Go to university labs daily.\n"
        "Education\n"
        "B.S. Computer Science, State University, Spring 2026\n"
    )
    prep = analyze_preprocessed_text(tricky)
    assert "experience" not in prep.detected_sections
    assert "education" in prep.detected_sections

    extracted = extract_skills(prep.cleaned_text)
    for fp in ("Spring", "Express.js", "Go", "REST APIs"):
        assert fp not in extracted.technical_skills
