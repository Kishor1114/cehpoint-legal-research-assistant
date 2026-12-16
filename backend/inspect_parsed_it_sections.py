
from pathlib import Path

from app.ingestion.pdf_parser import extract_pdf_pages
from app.ingestion.section_parser import parse_pages

pdf_path = Path("../data/source_documents/Information Technology Act, 2000.pdf")

extracted_pages = extract_pdf_pages(pdf_path)

pages = [
    (page["page_number"], page["text"])
    for page in extracted_pages
    if 7 <= page["page_number"] <= 37
]

records = parse_pages(pages, document_type="act", language="en")

print("\nALL SECTION RECORDS:\n")

for record in records:
    if record.node_type == "section":
        print(
            f"Section {record.section_number:5} | "
            f"Page {record.page_start} | "
            f"{(record.title or '')[:130]}"
        )

print("\nSECTION COUNT:", sum(r.node_type == "section" for r in records))
print("CHAPTER COUNT:", sum(r.node_type == "chapter" for r in records))
print("SUBSECTION COUNT:", sum(r.node_type == "subsection" for r in records))
