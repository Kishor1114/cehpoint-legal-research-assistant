
from pathlib import Path

from app.ingestion.pdf_parser import extract_pdf_pages
from app.ingestion.section_parser import parse_pages

pdf_path = Path("../data/source_documents/Information Technology Act, 2000.pdf")

extracted_pages = extract_pdf_pages(pdf_path)

# The actual Act body runs from printed PDF page 7 to page 37.
pages = [
    (page["page_number"], page["text"])
    for page in extracted_pages
    if 7 <= page["page_number"] <= 37
]

sections = parse_pages(pages, document_type="act", language="en")

print(f"\nTOTAL PARSED RECORDS: {len(sections)}")
print(f"SECTIONS: {sum(s.node_type == 'section' for s in sections)}")
print(f"SUBSECTIONS: {sum(s.node_type == 'subsection' for s in sections)}")
print(f"CHAPTERS: {sum(s.node_type == 'chapter' for s in sections)}")

print("\nFIRST 15 RECORDS:")
for section in sections[:15]:
    print(
        section.section_number,
        section.node_type,
        section.parent_number,
        section.title[:100] if section.title else ""
    )

print("\nLAST 20 RECORDS:")
for section in sections[-20:]:
    print(
        section.section_number,
        section.node_type,
        section.parent_number,
        section.title[:100] if section.title else ""
    )
