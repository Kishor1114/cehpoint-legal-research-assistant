
from collections import defaultdict

from app.ingestion.pdf_parser import extract_pdf_pages
from app.ingestion.section_parser import parse_pages

pdf_path = "../data/source_documents/Digital Personal Data Protection Act, 2023.pdf"

pages = extract_pdf_pages(pdf_path)

selected_pages = [
    page for page in pages
    if 5 <= page["page_number"] <= 23
]

records = parse_pages(
    [(page["page_number"], page["text"]) for page in selected_pages],
    document_type="act",
    language="en",
)

grouped = defaultdict(list)

for record in records:
    grouped[(record.section_number, record.node_type)].append(record)

duplicates = {
    key: items
    for key, items in grouped.items()
    if len(items) > 1
}

print("PAGES PARSED:", len(selected_pages))
print("TOTAL RECORDS:", len(records))
print("DUPLICATE KEYS:", len(duplicates))

for key, items in duplicates.items():
    print(f"\nDuplicate: {key}")

    for item in items:
        print(
            "Page:", item.page_start,
            "Title:", item.title,
            "Text:", item.full_text[:150]
        )

print("\nSECTION 44 CHECK")

for record in records:
    if record.section_number == "44":
        print("Section:", record.section_number)
        print("Pages:", record.page_start, "-", record.page_end)
        print("Text:", record.full_text[:1000])

print("\nSUBSECTIONS OF SECTION 44")

for record in records:
    if record.parent_number == "44":
        print(record.section_number, record.page_start, record.page_end)
