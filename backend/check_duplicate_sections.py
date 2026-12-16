
from collections import defaultdict
from pathlib import Path

from app.ingestion.pdf_parser import extract_pdf_pages
from app.ingestion.section_parser import parse_pages

pdf_path = Path(
    "../data/source_documents/Information Technology Act, 2000.pdf"
)

pages = extract_pdf_pages(pdf_path)

records = parse_pages(
    [(page["page_number"], page["text"]) for page in pages],
    document_type="act",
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

print("TOTAL RECORDS:", len(records))
print("DUPLICATE KEYS:", len(duplicates))

for key, items in duplicates.items():
    print(f"\nDUPLICATE: {key}")

    for item in items:
        print("  Title:", item.title)
        print("  Parent:", item.parent_number)
        print("  Pages:", item.page_start, "-", item.page_end)
        print("  Display order:", item.display_order)
        print("  Text:", item.full_text[:250].replace("\n", " "))
