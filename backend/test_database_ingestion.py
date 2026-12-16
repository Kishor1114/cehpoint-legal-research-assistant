
from sqlalchemy import select, func

from app.database.connection import SessionLocal, init_db
from app.database.models import LegalDocument, LegalSection
from app.ingestion.database_ingestion import ingest_pdf


init_db()


documents = [
    {
        "path": "../data/source_documents/Information Technology Act, 2000.pdf",
        "title": "Information Technology Act, 2000",
        "short_title": "IT Act, 2000",
        "document_type": "act",
        "version": "As on 27 June 2025",
        "page_range": (7, 37),
    },
    {
        "path": "../data/source_documents/Digital Personal Data Protection Act, 2023.pdf",
        "title": "Digital Personal Data Protection Act, 2023",
        "short_title": "DPDP Act, 2023",
        "document_type": "act",
        "version": "As on 19 November 2025",
        "page_range": (5, 23),
    },
    {
        "path": "../data/source_documents/DPDP Rules, 2025.pdf",
        "title": "Digital Personal Data Protection Rules, 2025",
        "short_title": "DPDP Rules, 2025",
        "document_type": "rules",
        "version": "Gazette publication 13 November 2025",
    },
    {
        "path": "../data/source_documents/IT Intermediary Rules, 2021.pdf",
        "title": "Information Technology (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021",
        "short_title": "IT Intermediary Rules, 2021",
        "document_type": "rules",
        "version": "Updated as on 10 February 2026",
    },
    {
        "path": "../data/source_documents/DPDP Rules 2025 - Corrigendum 10-12-2025.pdf",
        "title": "DPDP Rules, 2025 - Corrigendum dated 10 December 2025",
        "short_title": "DPDP Rules Corrigendum",
        "document_type": "rules",
        "version": "10 December 2025",
    },
]


with SessionLocal() as db:

    for item in documents:

        print(f"\nImporting: {item['title']}")

        result = ingest_pdf(
            db=db,
            file_path=item["path"],
            title=item["title"],
            short_title=item["short_title"],
            document_type=item["document_type"],
            version=item["version"],
            language="en",
            is_official_source=True,
            page_range=item.get("page_range"),
        )

        print(result)

    print("\n" + "=" * 55)
    print("DATABASE SUMMARY")
    print("=" * 55)

    total_documents = db.scalar(
        select(func.count()).select_from(LegalDocument)
    )

    total_sections = db.scalar(
        select(func.count()).select_from(LegalSection)
    )

    print("Total documents:", total_documents)
    print("Total section records:", total_sections)

    print("\nDOCUMENT-WISE RECORD COUNTS")

    all_documents = db.scalars(
        select(LegalDocument).order_by(LegalDocument.id)
    ).all()

    for document in all_documents:

        count = db.scalar(
            select(func.count())
            .select_from(LegalSection)
            .where(
                LegalSection.document_id == document.id
            )
        )

        print(f"\n{document.title}")
        print("Document ID:", document.id)
        print("Document type:", document.document_type)
        print("Records:", count)

    print("\n" + "=" * 55)
    print("INGESTION TEST COMPLETED")
    print("=" * 55)
