
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import LegalDocument, LegalSection
from app.ingestion.pdf_parser import (
    extract_pdf_pages,
    calculate_file_hash,
    get_pdf_metadata,
)
from app.ingestion.section_parser import parse_pages, ParsedSection


def ingest_pdf(
    db: Session,
    file_path: str | Path,
    title: str,
    document_type: str,
    short_title: str | None = None,
    issuing_authority: str | None = None,
    source_url: str | None = None,
    publication_date=None,
    effective_date=None,
    version: str | None = None,
    language: str = "en",
    is_official_source: bool = False,
    page_range: tuple[int, int] | None = None,
) -> dict:

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"Document not found: {path}")

    if document_type not in {"act", "rules"}:
        raise ValueError("document_type must be 'act' or 'rules'")

    if page_range is not None:
        start_page, end_page = page_range

        if start_page < 1 or end_page < start_page:
            raise ValueError("Invalid page_range. Use (start_page, end_page).")

    file_hash = calculate_file_hash(path)

    existing = db.scalar(
        select(LegalDocument).where(
            LegalDocument.file_hash == file_hash
        )
    )

    if existing:
        return {
            "status": "already_exists",
            "document_id": existing.id,
            "title": existing.title,
            "sections_inserted": 0,
        }

    pages = extract_pdf_pages(path)
    metadata = get_pdf_metadata(path)

    # Optionally restrict parsing to a specific page range.
    if page_range is not None:
        start_page, end_page = page_range

        pages = [
            page
            for page in pages
            if start_page <= page["page_number"] <= end_page
        ]

        if not pages:
            raise ValueError(
                f"No PDF pages found in range {start_page}-{end_page}"
            )

    parsed_records = parse_pages(
        [(page["page_number"], page["text"]) for page in pages],
        document_type=document_type,
        language=language,
    )

    if not parsed_records:
        if "corrigendum" not in path.name.lower():
            raise ValueError(f"No sections or rules parsed from {path.name}")

        parsed_records = [
            ParsedSection(
                section_number="CORRIGENDUM",
                node_type="document",
                title="Corrigendum",
                full_text="\n\n".join(
                    page["text"]
                    for page in pages
                    if page["text"].strip()
                ),
                page_start=pages[0]["page_number"],
                page_end=pages[-1]["page_number"],
                display_order=0,
            )
        ]

    document = LegalDocument(
        title=title,
        short_title=short_title,
        document_type=document_type,
        jurisdiction="India",
        issuing_authority=issuing_authority,
        source_url=source_url,
        source_filename=path.name,
        publication_date=publication_date,
        effective_date=effective_date,
        version=version,
        language="English" if language == "en" else language,
        file_hash=file_hash,
        is_official_source=is_official_source,
        source_metadata={
            "page_count": metadata["page_count"],
            "pdf_metadata": metadata["metadata"],
            "sha256": file_hash,
            "parsed_page_range": (
                list(page_range) if page_range else None
            ),
        },
    )

    try:
        db.add(document)
        db.flush()

        section_ids = {}
        inserted = 0

        # Parent records must be inserted before their subsections.
        ordered_records = sorted(
            parsed_records,
            key=lambda item: (
                item.display_order,
                item.parent_number is not None,
            ),
        )

        for record in ordered_records:
            parent_id = None

            if record.parent_number is not None:
                parent_node_type = (
                    "section" if document_type == "act" else "rule"
                )

                parent_key = (
                    record.parent_number,
                    parent_node_type,
                )

                parent_id = section_ids.get(parent_key)

                if parent_id is None:
                    raise ValueError(
                        f"Parent not found for {record.section_number}: "
                        f"{record.parent_number}"
                    )

            section = LegalSection(
                document_id=document.id,
                parent_id=parent_id,
                section_number=record.section_number,
                node_type=record.node_type,
                title=record.title,
                full_text=record.full_text,
                page_start=record.page_start,
                page_end=record.page_end,
                display_order=record.display_order,
            )

            db.add(section)
            db.flush()

            if record.parent_number is None:
                section_ids[
                    (record.section_number, record.node_type)
                ] = section.id

            inserted += 1

        db.commit()

        return {
            "status": "success",
            "document_id": document.id,
            "title": document.title,
            "pages": metadata["page_count"],
            "parsed_pages": len(pages),
            "sections_inserted": inserted,
            "document_type": document_type,
        }

    except Exception:
        db.rollback()
        raise
