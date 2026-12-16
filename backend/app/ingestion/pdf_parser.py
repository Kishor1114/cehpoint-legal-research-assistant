
from pathlib import Path
from hashlib import sha256

import pymupdf


def extract_pdf_pages(file_path: str | Path) -> list[dict]:
    """
    Extract text from a PDF while preserving page numbers.

    Returns one dictionary per page:
    {
        "page_number": 1,
        "text": "...",
        "character_count": 1234
    }
    """
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")

    if path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported.")

    pages = []

    try:
        with pymupdf.open(path) as document:
            if document.is_encrypted:
                raise ValueError(f"Encrypted PDF cannot be processed: {path.name}")

            for page_number, page in enumerate(document, start=1):
                text = page.get_text("text")

                pages.append({
                    "page_number": page_number,
                    "text": text.strip(),
                    "character_count": len(text.strip()),
                })

    except Exception as exc:
        if isinstance(exc, (ValueError, FileNotFoundError)):
            raise
        raise RuntimeError(
            f"Failed to extract text from {path.name}: {exc}"
        ) from exc

    if not pages:
        raise ValueError(f"No pages found in PDF: {path.name}")

    return pages


def calculate_file_hash(file_path: str | Path) -> str:
    """Return the SHA-256 hash of a file for source-version tracking."""
    path = Path(file_path)
    digest = sha256()

    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


def get_pdf_metadata(file_path: str | Path) -> dict:
    """Read PDF metadata without treating it as proof of legal authority."""
    path = Path(file_path)

    with pymupdf.open(path) as document:
        return {
            "filename": path.name,
            "page_count": len(document),
            "metadata": document.metadata or {},
            "sha256": calculate_file_hash(path),
        }
