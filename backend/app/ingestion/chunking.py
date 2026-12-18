
from sqlalchemy.orm import Session

from app.database.models import LegalSection, LegalChunk


CHUNK_SIZE = 1800
CHUNK_OVERLAP = 250

# Avoid separately indexing child nodes when their full text
# is already included in the parent section or rule.
INDEXABLE_NODE_TYPES = {
    "section",
    "rule",
    "schedule",
    "document",
}


def split_into_chunks(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[str]:

    text = " ".join(text.split())

    if not text:
        return []

    if chunk_size <= overlap:
        raise ValueError("Chunk size must be greater than overlap.")

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))

        if end < len(text):
            boundary = text.rfind(" ", start + int(chunk_size * 0.65), end)

            if boundary > start:
                end = boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = max(end - overlap, start + 1)

    return chunks


def build_section_chunks(db: Session) -> dict:

    sections = (
        db.query(LegalSection)
        .filter(LegalSection.node_type.in_(INDEXABLE_NODE_TYPES))
        .order_by(LegalSection.document_id, LegalSection.display_order)
        .all()
    )

    total_chunks = 0
    sections_processed = 0

    try:
        for section in sections:

            # Remove previous chunks to make rebuilding idempotent.
            db.query(LegalChunk).filter(
                LegalChunk.section_id == section.id
            ).delete(synchronize_session=False)

            text = section.full_text or ""

            # Include the heading as context for each chunk.
            if section.title:
                text = f"{section.section_number}. {section.title}\n{text}"

            chunks = split_into_chunks(text)

            for index, content in enumerate(chunks):
                db.add(
                    LegalChunk(
                        section_id=section.id,
                        chunk_index=index,
                        content=content,
                        token_count=len(content.split()),
                        embedding_model=None,
                    )
                )

            total_chunks += len(chunks)
            sections_processed += 1

        db.commit()

        return {
            "sections_processed": sections_processed,
            "chunks_created": total_chunks,
        }

    except Exception:
        db.rollback()
        raise
