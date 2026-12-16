
from pathlib import Path
import pymupdf

pdf_path = Path("../data/source_documents/Information Technology Act, 2000.pdf")

with pymupdf.open(pdf_path) as document:
    for page_number in [12, 13, 34, 35, 36]:
        page = document[page_number - 1]

        print(f"\n{'=' * 20} PDF PAGE {page_number} {'=' * 20}")

        for index, raw_line in enumerate(page.get_text("text").splitlines()):
            line = raw_line.strip()

            if line:
                print(f"{index:03}: {line}")
