
from sqlalchemy.orm import Session

from app.database.models import LegalSection, LegalDocument
from app.retrieval.search import search_legal_sections
from app.retrieval.vector_search import semantic_search


def reciprocal_rank_fusion(
    keyword_results: list[dict],
    semantic_results: list[dict],
    limit: int = 10,
    k: int = 60,
) -> list[dict]:

    combined = {}

    for rank, result in enumerate(keyword_results, start=1):
        section_id = result["section_id"]

        if section_id not in combined:
            combined[section_id] = {
                "section_id": section_id,
                "rrf_score": 0.0,
                "keyword_rank": None,
                "semantic_rank": None,
                "matched_chunks": [],
                "priority_match": False,
                "priority_order": 999,
            }

        combined[section_id]["rrf_score"] += 1 / (k + rank)
        combined[section_id]["keyword_rank"] = rank

    seen_semantic_sections = set()

    for rank, result in enumerate(semantic_results, start=1):
        section_id = result["section_id"]

        if section_id not in combined:
            combined[section_id] = {
                "section_id": section_id,
                "rrf_score": 0.0,
                "keyword_rank": None,
                "semantic_rank": None,
                "matched_chunks": [],
                "priority_match": False,
                "priority_order": 999,
            }

        if section_id not in seen_semantic_sections:
            combined[section_id]["rrf_score"] += 1 / (k + rank)
            combined[section_id]["semantic_rank"] = rank
            seen_semantic_sections.add(section_id)

        combined[section_id]["matched_chunks"].append({
            "chunk_id": result["chunk_id"],
            "content": result["content"],
            "distance": result["distance"],
        })

    ranked = sorted(
        combined.values(),
        key=lambda item: item["rrf_score"],
        reverse=True,
    )

    return ranked[:limit]


def detect_query_intent(query: str) -> str:

    q = query.lower()

    if any(word in q for word in [
        "penalty", "penalties", "fine", "fines",
        "how much", "punishment"
    ]):
        if any(word in q for word in [
            "security safeguard", "security safeguards",
            "protect personal data", "data breach"
        ]):
            return "security_penalty"

        return "penalty"

    if "notice" in q and any(word in q for word in [
        "data principal", "data fiduciary", "personal data"
    ]):
        return "notice"

    if "consent" in q and any(word in q for word in [
        "processing", "data principal", "personal data"
    ]):
        return "consent"

    if any(phrase in q for phrase in [
        "general obligations of data fiduciary",
        "general obligations of a data fiduciary",
        "overall obligations of data fiduciary",
        "overall obligations of a data fiduciary",
    ]):
        return "data_fiduciary"

    if any(phrase in q for phrase in [
        "protect personal information",
        "protect personal data",
        "security safeguards",
        "secure personal data"
    ]):
        return "security"

    return "general"


def get_priority_provisions(intent: str) -> list[tuple[str, str]]:

    provisions = {
        "security": [
            ("Digital Personal Data Protection Act, 2023", "8"),
            ("Digital Personal Data Protection Rules, 2025", "6"),
            ("Information Technology Act, 2000", "43A"),
        ],

        "security_penalty": [
            ("Digital Personal Data Protection Act, 2023", "8"),
            ("Digital Personal Data Protection Rules, 2025", "6"),
            ("Digital Personal Data Protection Act, 2023", "33"),
            ("Digital Personal Data Protection Act, 2023", "SCHEDULE"),
        ],

        "notice": [
            ("Digital Personal Data Protection Act, 2023", "5"),
            ("Digital Personal Data Protection Rules, 2025", "3"),
        ],

        "consent": [
            ("Digital Personal Data Protection Act, 2023", "6"),
            ("Digital Personal Data Protection Rules, 2025", "10"),
        ],

        "data_fiduciary": [
            ("Digital Personal Data Protection Act, 2023", "6"),
            ("Digital Personal Data Protection Act, 2023", "7"),
            ("Digital Personal Data Protection Act, 2023", "8"),
            ("Digital Personal Data Protection Act, 2023", "9"),
            ("Digital Personal Data Protection Act, 2023", "10"),
            ("Digital Personal Data Protection Rules, 2025", "3"),
            ("Digital Personal Data Protection Rules, 2025", "9"),
            ("Digital Personal Data Protection Rules, 2025", "13"),
        ],
    }

    return provisions.get(intent, [])


def hybrid_search_legal_sections(
    db: Session,
    query: str,
    limit: int = 10,
    candidate_limit: int = 30,
    document_type: str | None = None,
) -> list[dict]:

    keyword_results = search_legal_sections(
        db=db,
        query=query,
        limit=candidate_limit,
        document_type=document_type,
    )

    semantic_results = semantic_search(
        query=query,
        limit=candidate_limit,
    )

    if document_type:
        semantic_results = [
            result for result in semantic_results
            if db.query(LegalDocument.document_type)
            .filter(LegalDocument.id == result["document_id"])
            .scalar() == document_type
        ]

    fused_results = reciprocal_rank_fusion(
        keyword_results=keyword_results,
        semantic_results=semantic_results,
        limit=candidate_limit,
    )

    # Add and mark priority provisions.
    intent = detect_query_intent(query)
    priority_provisions = get_priority_provisions(intent)

    for priority_index, (document_title, section_number) in enumerate(
        priority_provisions
    ):

        section = (
            db.query(LegalSection)
            .join(LegalDocument)
            .filter(
                LegalDocument.title == document_title,
                LegalSection.section_number == section_number,
                LegalSection.node_type.in_(
                    ["section", "rule", "schedule"]
                ),
            )
            .first()
        )

        if not section:
            continue

        existing = next(
            (
                item for item in fused_results
                if item["section_id"] == section.id
            ),
            None,
        )

        if existing:
            existing["priority_match"] = True
            existing["priority_order"] = priority_index

        else:
            fused_results.append({
                "section_id": section.id,
                "rrf_score": 0.0,
                "keyword_rank": None,
                "semantic_rank": None,
                "matched_chunks": [],
                "priority_match": True,
                "priority_order": priority_index,
            })

    # Sort priority provisions in their defined order.
    fused_results.sort(
        key=lambda item: (
            0 if item.get("priority_match") else 1,
            item.get("priority_order", 999),
            -item["rrf_score"],
        )
    )

    if intent == "security_penalty":
        fused_results = [
            item for item in fused_results
            if item.get("priority_match")
        ]

    final_results = []

    for item in fused_results:

        section = (
            db.query(LegalSection)
            .filter(LegalSection.id == item["section_id"])
            .first()
        )

        if not section:
            continue

        document = section.document

        final_results.append({
            "section_id": section.id,
            "section_number": section.section_number,
            "node_type": section.node_type,
            "title": section.title,
            "full_text": section.full_text,
            "page_start": section.page_start,
            "page_end": section.page_end,
            "document_id": document.id,
            "document_title": document.title,
            "short_title": document.short_title,
            "document_type": document.document_type,
            "version": document.version,
            "source_filename": document.source_filename,
            "relevance_score": item["rrf_score"],
            "keyword_rank": item["keyword_rank"],
            "semantic_rank": item["semantic_rank"],
            "matched_chunks": item["matched_chunks"],
            "priority_match": item["priority_match"],
        })

        if len(final_results) >= limit:
            break

    return final_results
