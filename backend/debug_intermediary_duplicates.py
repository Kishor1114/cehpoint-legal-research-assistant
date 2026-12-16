
from collections import defaultdict

from app.ingestion.pdf_parser import extract_pdf_pages
from app.ingestion.section_parser import parse_pages

PDF_PATH = "../data/source_documents/IT Intermediary Rules, 2021.pdf"

pages = extract_pdf_pages(PDF_PATH)

records = parse_pages(
    [(page["page_number"], page["text"]) for page in pages],
    document_type="rules",
    language="en",
)

grouped = defaultdict(list)

for record in records:
    key = (record.section_number, record.node_type)
    grouped[key].append(record)

duplicates = {
    key: items
    for key, items in grouped.items()
    if len(items) > 1
}

print("TOTAL PARSED RECORDS:", len(records))
print("TOTAL DUPLICATE KEYS:", len(duplicates))

for (number, node_type), items in duplicates.items():
    print(f"\n{'=' * 65}")
    print(f"DUPLICATE: {node_type} {number}")

    for item in items:
        print(f"\nPage: {item.page_start} - {item.page_end}")
        print("Title:", item.title)
        print("Text:", item.full_text[:700])
