
from pathlib import Path
import pymupdf

from app.ingestion.section_parser import (
    SECTION_PATTERN,
    CHAPTER_PATTERN,
    SCHEDULE_PATTERN,
)

pdf_path = Path("../data/source_documents/Information Technology Act, 2000.pdf")

with pymupdf.open(pdf_path) as document:
    for page_number, page in enumerate(document, start=1):
        lines = page.get_text("text").splitlines()

        for line_number, raw_line in enumerate(lines, start=1):
            line = raw_line.strip()

            if not line:
                continue

            if SCHEDULE_PATTERN.match(line):
                print(f"\nSCHEDULE | Page {page_number}, Line {line_number}")
                print(line[:200])

            elif CHAPTER_PATTERN.match(line):
                print(f"\nCHAPTER | Page {page_number}, Line {line_number}")
                print(line[:200])

            elif SECTION_PATTERN.match(line):
                print(f"SECTION MATCH | Page {page_number}, Line {line_number}")
                print(line[:200])

        if page_number >= 44:
            break
