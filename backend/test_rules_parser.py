
from pathlib import Path
import pymupdf

from app.ingestion.section_parser import parse_pages

pdf_path = Path("../data/source_documents/DPDP Rules, 2025.pdf")

pages = []

with pymupdf.open(pdf_path) as document:
    for page_number, page in enumerate(document, start=1):
        pages.append((page_number, page.get_text("text")))

sections = parse_pages(
    pages,
    document_type="rules",
    language="en",
)

rules = [item for item in sections if item.node_type == "rule"]
subsections = [item for item in sections if item.node_type == "subsection"]
chapters = [item for item in sections if item.node_type == "chapter"]

print("Total parsed records:", len(sections))
print("Rules:", len(rules))
print("Subsections:", len(subsections))
print("Chapters:", len(chapters))

print("\nALL DETECTED RULES:")

for item in rules:
    print(
        f"Rule {item.section_number} | "
        f"Pages {item.page_start}-{item.page_end} | "
        f"{item.title}"
    )

print("\nLAST 10 SUBSECTIONS:")

for item in subsections[-10:]:
    print(
        f"{item.section_number} | "
        f"Parent: {item.parent_number} | "
        f"Pages {item.page_start}-{item.page_end}"
    )
