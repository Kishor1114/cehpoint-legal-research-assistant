from pathlib import Path
import pymupdf

pdf_path = Path("../data/source_documents/DPDP Rules 2025 - Corrigendum 16-12-2025.pdf")

with pymupdf.open(pdf_path) as document:
    for number, page in enumerate(document, start=1):
        print(f"\n--- PAGE {number} ---\n")
        print(page.get_text("text"))
