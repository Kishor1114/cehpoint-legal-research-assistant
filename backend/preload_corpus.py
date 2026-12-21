
from pathlib import Path

from sqlalchemy import select, func

from app.database.connection import SessionLocal, init_db
from app.database.models import LegalDocument, LegalSection
from app.ingestion.database_ingestion import ingest_pdf


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = PROJECT_ROOT / "data" / "source_documents"

DOCUMENTS = [
    {
        "filename": "Information Technology Act, 2000.pdf",
        "title": "Information Technology Act, 2000",
        "short_title": "IT Act, 2000",
        "document_type": "act",
        "version": "As on 27 June 2025",
        "page_range": (7, 37),
    },
    {
        "filename": "Digital Personal Data Protection Act, 2023.pdf",
        "title": "Digital Personal Data Protection Act, 2023",
        "short_title": "DPDP Act, 2023",
        "document_type": "act",
        "version": "As on 19 November 2025",
        "page_range": (5, 23),
    },
    {
        "filename": "DPDP Rules, 2025.pdf",
        "title": "Digital Personal Data Protection Rules, 2025",
        "short_title": "DPDP Rules, 2025",
        "document_type": "rules",
        "version": "Gazette publication 13 November 2025",
    },
    {
        "filename": "IT Intermediary Rules, 2021.pdf",
        "title": "Information Technology (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021",
        "short_title": "IT Intermediary Rules, 2021",
        "document_type": "rules",
        "version": "Updated as on 10 February 2026",
    },
    {
        "filename": "DPDP Rules 2025 - Corrigendum 10-12-2025.pdf",
        "title": "DPDP Rules, 2025 - Corrigendum dated 10 December 2025",
        "short_title": "DPDP Rules Corrigendum",
        "document_type": "rules",
        "version": "10 December 2025",
    },
]


def main():
    print("=" * 60)
    print("CEHPOINT LEGAL CORPUS PRELOADER")
    print("=" * 60)

    for item in DOCUMENTS:
        path = SOURCE_DIR / item["filename"]

        if not path.is_file():
            raise FileNotFoundError(f"Missing corpus file: {path}")

    init_db()

    with SessionLocal() as db:
        for item in DOCUMENTS:
            print(f"\nImporting: {item['title']}")

            result = ingest_pdf(
                db=db,
                file_path=SOURCE_DIR / item["filename"],
                title=item["title"],
                short_title=item["short_title"],
                document_type=item["document_type"],
                version=item["version"],
                language="en",
                is_official_source=True,
                page_range=item.get("page_range"),
            )

            print(result)

        total_documents = db.scalar(
            select(func.count()).select_from(LegalDocument)
        )

        total_sections = db.scalar(
            select(func.count()).select_from(LegalSection)
        )

        print("\n" + "=" * 60)
        print("CORPUS PRELOAD SUMMARY")
        print("=" * 60)
        print("Total documents:", total_documents)
        print("Total section records:", total_sections)

        if total_documents < len(DOCUMENTS):
            raise RuntimeError("Corpus preload incomplete.")

        print("\nCorpus preload completed successfully.")


if __name__ == "__main__":
    main()
