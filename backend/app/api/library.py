
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import LegalDocument, LegalSection

router = APIRouter(prefix="/api/library", tags=["Legal Library"])


def document_summary(document, section_count):
    return {
        "id": document.id,
        "title": document.title,
        "short_title": document.short_title,
        "document_type": document.document_type,
        "jurisdiction": document.jurisdiction,
        "issuing_authority": document.issuing_authority,
        "source_url": document.source_url,
        "publication_date": document.publication_date,
        "effective_date": document.effective_date,
        "version": document.version,
        "language": document.language,
        "is_official_source": document.is_official_source,
        "section_count": section_count,
    }


def section_node(section, include_text=False):
    node = {
        "id": section.id,
        "section_number": section.section_number,
        "node_type": section.node_type,
        "title": section.title,
        "page_start": section.page_start,
        "page_end": section.page_end,
        "children": [],
    }

    if include_text:
        node["full_text"] = section.full_text

    return node


@router.get("/documents")
def list_documents(db: Session = Depends(get_db)):
    rows = (
        db.query(
            LegalDocument,
            func.count(LegalSection.id).label("section_count"),
        )
        .outerjoin(
            LegalSection,
            LegalSection.document_id == LegalDocument.id,
        )
        .group_by(LegalDocument.id)
        .order_by(LegalDocument.title.asc())
        .all()
    )

    return {
        "total": len(rows),
        "documents": [
            document_summary(document, section_count)
            for document, section_count in rows
        ],
    }


@router.get("/documents/{document_id}")
def get_document(document_id: int, db: Session = Depends(get_db)):
    document = (
        db.query(LegalDocument)
        .filter(LegalDocument.id == document_id)
        .first()
    )

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    section_count = (
        db.query(func.count(LegalSection.id))
        .filter(LegalSection.document_id == document_id)
        .scalar()
    )

    result = document_summary(document, section_count)

    result.update({
        "source_filename": document.source_filename,
        "file_hash": document.file_hash,
        "source_metadata": document.source_metadata,
        "created_at": document.created_at,
        "updated_at": document.updated_at,
    })

    return result


@router.get("/documents/{document_id}/sections")
def get_document_sections(
    document_id: int,
    include_text: bool = False,
    db: Session = Depends(get_db),
):
    document = (
        db.query(LegalDocument)
        .filter(LegalDocument.id == document_id)
        .first()
    )

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    sections = (
        db.query(LegalSection)
        .filter(LegalSection.document_id == document_id)
        .order_by(
            LegalSection.display_order.asc(),
            LegalSection.id.asc(),
        )
        .all()
    )

    nodes = {}
    roots = []

    for section in sections:
        nodes[section.id] = section_node(section, include_text)

    for section in sections:
        node = nodes[section.id]

        if section.parent_id and section.parent_id in nodes:
            nodes[section.parent_id]["children"].append(node)
        else:
            roots.append(node)

    return {
        "document_id": document_id,
        "document_title": document.title,
        "total_sections": len(sections),
        "sections": roots,
    }


@router.get("/search")
def search_library(
    q: str = Query(..., min_length=2, max_length=300),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    search_term = f"%{q.strip()}%"

    matching_documents = (
        db.query(LegalDocument)
        .filter(
            or_(
                LegalDocument.title.ilike(search_term),
                LegalDocument.short_title.ilike(search_term),
                LegalDocument.document_type.ilike(search_term),
                LegalDocument.issuing_authority.ilike(search_term),
            )
        )
        .limit(limit)
        .all()
    )

    matching_sections = (
        db.query(LegalSection)
        .filter(
            or_(
                LegalSection.section_number.ilike(search_term),
                LegalSection.title.ilike(search_term),
                LegalSection.full_text.ilike(search_term),
            )
        )
        .limit(limit)
        .all()
    )

    document_results = [
        {
            "id": document.id,
            "title": document.title,
            "short_title": document.short_title,
            "document_type": document.document_type,
            "match_type": "document",
        }
        for document in matching_documents
    ]

    section_results = [
        {
            "id": section.id,
            "document_id": section.document_id,
            "document_title": section.document.title,
            "section_number": section.section_number,
            "node_type": section.node_type,
            "title": section.title,
            "snippet": (
                section.full_text[:400]
                if section.full_text
                else ""
            ),
            "match_type": "section",
        }
        for section in matching_sections
    ]

    return {
        "query": q,
        "total_documents": len(document_results),
        "total_sections": len(section_results),
        "documents": document_results,
        "sections": section_results,
    }
