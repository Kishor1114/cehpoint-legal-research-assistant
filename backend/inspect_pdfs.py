from pathlib import Path
import pymupdf
import re

source_dir = Path("../data/source_documents")

for pdf_path in sorted(source_dir.glob("*.pdf")):
    print("\n" + "=" * 85)
    print(f"DOCUMENT: {pdf_path.name}")

    doc = pymupdf.open(pdf_path)
    total_chars = 0
    empty_pages = []

    for page_number, page in enumerate(doc, start=1):
        page_text = page.get_text("text").strip()
        total_chars += len(page_text)

        if len(page_text) < 30:
            empty_pages.append(page_number)

    print(f"Pages: {len(doc)}")
    print(f"Total extracted characters: {total_chars}")
    print(f"Pages with fewer than 30 characters: {empty_pages}")

    for page_number in range(min(2, len(doc))):
        page = doc[page_number]
        print(f"\n--- PAGE {page_number + 1} PREVIEW ---")
        print(page.get_text("text")[:1800])

    print("\n--- POSSIBLE PROVISION HEADINGS ---")

    matches = []
    for page_number, page in enumerate(doc, start=1):
        for line in page.get_text("text").splitlines():
            line = line.strip()
            if re.match(
                r"^(?:(?:Section|Rule)\s+)?\d+[A-Z]?(?:\.|\s)",
                line,
                re.IGNORECASE,
            ):
                matches.append((page_number, line))

    for page_number, heading in matches[:20]:
        print(f"Page {page_number}: {heading}")

    print(f"Possible headings found: {len(matches)}")
    doc.close()
