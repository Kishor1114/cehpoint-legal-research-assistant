
from pathlib import Path
import pymupdf

pdf_path = Path("../data/source_documents/Information Technology Act, 2000.pdf")

with pymupdf.open(pdf_path) as document:
    for page_number in range(7, len(document) + 1):
        if page_number not in range(7, 10) and page_number not in range(36, 45):
            continue

        page = document[page_number - 1]
        lines = page.get_text("text").splitlines()

        print(f"\n{'=' * 25} PDF PAGE {page_number} {'=' * 25}")

        for line in lines:
            line = line.strip()
            if line:
                print(line[:200])
