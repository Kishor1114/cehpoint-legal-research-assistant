
from pathlib import Path
import pymupdf

pdf_path = Path(
    "../data/source_documents/Information Technology Act, 2000.pdf"
)

target_pages = [20, 26, 36]

with pymupdf.open(pdf_path) as document:
    for page_number in target_pages:
        page = document[page_number - 1]
        lines = page.get_text("text").splitlines()

        print(f"\n{'=' * 20} PDF PAGE {page_number} {'=' * 20}")

        for index, raw_line in enumerate(lines):
            line = raw_line.strip()

            if not line:
                continue

            if (
                page_number == 26
                or "word" in line.lower()
                or "clause" in line.lower()
                or "omitted" in line.lower()
                or "subs." in line.lower()
                or "ins." in line.lower()
            ):
                print(f"{index:03}: {line}")
