
from pathlib import Path
import re
import pymupdf

pdf_path = Path("../data/source_documents/DPDP Rules, 2025.pdf")

heading_pattern = re.compile(
    r"^\s*(\d{1,2})\.\s+([A-Z][A-Za-z].*)$"
)

devanagari_pattern = re.compile(r"[\u0900-\u097F]")

with pymupdf.open(pdf_path) as document:
    for page_number, page in enumerate(document, start=1):
        lines = [
            line.strip()
            for line in page.get_text("text").splitlines()
            if line.strip()
        ]

        if not lines:
            continue

        devanagari_count = sum(
            bool(devanagari_pattern.search(line))
            for line in lines
        )

        english_count = sum(
            bool(re.search(r"[A-Za-z]", line))
            for line in lines
        )

        print(f"\n{'=' * 75}")
        print(f"PAGE {page_number}")
        print(
            f"Lines: {len(lines)} | "
            f"Devanagari lines: {devanagari_count} | "
            f"English lines: {english_count}"
        )

        print("\nFIRST 5 NON-EMPTY LINES:")
        for line in lines[:5]:
            print(line[:180])

        candidates = [
            (index + 1, line)
            for index, line in enumerate(lines)
            if heading_pattern.match(line)
        ]

        if candidates:
            print("\nPOSSIBLE ENGLISH RULE HEADINGS:")
            for line_number, line in candidates:
                if not devanagari_pattern.search(line):
                    print(f"Line {line_number}: {line[:220]}")