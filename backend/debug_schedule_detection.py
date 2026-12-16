
from pathlib import Path
import pymupdf

from app.ingestion.section_parser import (
    SCHEDULE_PATTERN,
    RULE_PATTERN,
)

pdf_path = Path("../data/source_documents/DPDP Rules, 2025.pdf")

with pymupdf.open(pdf_path) as document:
    for page_number, page in enumerate(document, start=1):
        if page_number < 24:
            continue

        lines = page.get_text("text").splitlines()

        for line_number, raw_line in enumerate(lines, start=1):
            line = raw_line.strip()

            if not line:
                continue

            if SCHEDULE_PATTERN.match(line):
                print(
                    f"\nSCHEDULE MATCH: Page {page_number}, "
                    f"Line {line_number}"
                )
                print(line)

            if RULE_PATTERN.match(line):
                print(
                    f"RULE MATCH: Page {page_number}, "
                    f"Line {line_number}"
                )
                print(line[:180])
