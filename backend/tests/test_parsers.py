import hashlib

import pymupdf
import pytest

from app.ingestion.pdf_parser import (
    extract_pdf_pages,
    calculate_file_hash,
    get_pdf_metadata,
)
from app.ingestion.section_parser import (
    clean_text,
    parse_sections,
    parse_pages,
)


def create_sample_pdf(path):
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Legal Research Test Document")
    page.insert_text((72, 100), "Section 1 test content")
    document.save(path)
    document.close()


def test_extract_pdf_pages(tmp_path):
    pdf_path = tmp_path / "sample.pdf"
    create_sample_pdf(pdf_path)

    pages = extract_pdf_pages(pdf_path)

    assert len(pages) == 1
    assert pages[0]["page_number"] == 1
    assert "Legal Research Test Document" in pages[0]["text"]
    assert pages[0]["character_count"] == len(pages[0]["text"])


def test_extract_pdf_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        extract_pdf_pages(tmp_path / "missing.pdf")


def test_extract_pdf_rejects_non_pdf(tmp_path):
    file_path = tmp_path / "sample.txt"
    file_path.write_text("Not a PDF")

    with pytest.raises(ValueError, match="Only PDF files"):
        extract_pdf_pages(file_path)


def test_calculate_file_hash(tmp_path):
    file_path = tmp_path / "sample.txt"
    content = b"Legal research test content"
    file_path.write_bytes(content)

    expected_hash = hashlib.sha256(content).hexdigest()

    assert calculate_file_hash(file_path) == expected_hash


def test_get_pdf_metadata(tmp_path):
    pdf_path = tmp_path / "sample.pdf"
    create_sample_pdf(pdf_path)

    metadata = get_pdf_metadata(pdf_path)

    assert metadata["filename"] == "sample.pdf"
    assert metadata["page_count"] == 1
    assert len(metadata["sha256"]) == 64
    assert isinstance(metadata["metadata"], dict)


def test_parse_sections_detects_section_headings():
    text = """
1. Definitions
This section defines important terms.
2. Applicability
This section describes applicability.
"""

    sections = parse_sections(text)

    assert len(sections) == 2
    assert sections[0].section_number == "1"
    assert sections[0].node_type == "section"
    assert sections[0].title == "Definitions"
    assert sections[1].section_number == "2"
    assert sections[1].title == "Applicability"


def test_parse_sections_detects_subsections():
    text = """
1. Definitions
(1) Every person shall follow the rules.
(2) Every organisation shall comply.
2. Applicability
This section applies to all entities.
"""

    sections = parse_sections(text)

    subsection = next(
        item for item in sections
        if item.section_number == "1(1)"
    )

    assert subsection.node_type == "subsection"
    assert subsection.parent_number == "1"
    assert "Every person" in subsection.full_text


def test_parse_rules_detects_rule_nodes():
    text = """
1. Registration
Every entity must register.
2. Compliance
Every entity must comply.
"""

    sections = parse_sections(text, document_type="rules")

    assert len(sections) == 2
    assert all(item.node_type == "rule" for item in sections)


def test_parse_pages_preserves_page_numbers():
    pages = [
        (3, "1. Definitions\nFirst page content"),
        (4, "Continued content\n2. Applicability\nSecond section"),
    ]

    sections = parse_pages(pages)

    first_section = next(
        item for item in sections
        if item.section_number == "1"
    )

    second_section = next(
        item for item in sections
        if item.section_number == "2"
    )

    assert first_section.page_start == 3
    assert first_section.page_end == 4
    assert second_section.page_start == 4


def test_parse_sections_rejects_invalid_document_type():
    with pytest.raises(ValueError, match="document_type"):
        parse_sections("1. Test", document_type="invalid")


def test_parse_sections_rejects_invalid_language():
    with pytest.raises(ValueError, match="language"):
        parse_sections("1. Test", language="invalid")


def test_parse_sections_returns_empty_for_empty_text():
    assert parse_sections("") == []
    assert parse_sections("   ") == []


def test_clean_text_removes_null_and_extra_spaces():
    result = clean_text("  Legal\x00   Research\u00a0 Assistant  ")

    assert result == "Legal Research Assistant"
