from pathlib import Path
from app.ingestion.pdf_parser import extract_pdf_pages, get_pdf_metadata

source_dir = Path("../data/source_documents")

for pdf_path in sorted(source_dir.glob("*.pdf")):
    pages = extract_pdf_pages(pdf_path)
    metadata = get_pdf_metadata(pdf_path)

    total_characters = sum(
        page["character_count"] for page in pages
    )

    print(f"\nDocument: {pdf_path.name}")
    print(f"Pages: {len(pages)}")
    print(f"Characters: {total_characters}")
    print(f"SHA256: {metadata['sha256']}")
