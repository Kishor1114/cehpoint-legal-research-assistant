
from pathlib import Path

from app.database.connection import SessionLocal
from app.database.models import LegalDocument, LegalSection
from app.ingestion.pdf_parser import (
    extract_pdf_pages,
    calculate_file_hash,
)

PDF_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "source_documents"
    / "Digital Personal Data Protection Act, 2023.pdf"
)

db = SessionLocal()

try:
    document = (
        db.query(LegalDocument)
        .filter(
            LegalDocument.title
            == "Digital Personal Data Protection Act, 2023"
        )
        .first()
    )

    if not document:
        raise RuntimeError("DPDP Act document not found.")

    existing = (
        db.query(LegalSection)
        .filter(
            LegalSection.document_id == document.id,
            LegalSection.section_number == "SCHEDULE",
            LegalSection.node_type == "schedule",
        )
        .first()
    )

    if existing:
        print("Schedule already exists. No changes made.")
    else:
        pages = extract_pdf_pages(str(PDF_PATH))

        schedule_page = next(
            (
                page for page in pages
                if page["page_number"] == 24
            ),
            None,
        )

        if not schedule_page:
            raise RuntimeError("Schedule page 24 not found.")

        schedule = LegalSection(
            document_id=document.id,
            parent_id=None,
            section_number="SCHEDULE",
            node_type="schedule",
            title="Schedule — Penalties",
            full_text=schedule_page["text"],
            page_start=24,
            page_end=24,
            source_locator="PDF page 24",
            display_order=1000,
        )

        db.add(schedule)
        db.commit()

        print("DPDP Schedule successfully inserted.")
        print("Document:", document.title)
        print("Page:", schedule.page_start)
        print("Title:", schedule.title)

finally:
    db.close()
