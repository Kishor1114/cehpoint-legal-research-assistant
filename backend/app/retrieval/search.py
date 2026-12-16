
import re

from sqlalchemy import select, or_
from sqlalchemy.orm import Session, joinedload

from app.database.models import LegalDocument, LegalSection


STOPWORDS = {
    "what", "are", "the", "for", "and", "or", "is", "in",
    "of", "to", "a", "an", "how", "does", "do", "can",
    "under", "with", "on", "about", "explain", "please",
    "failure", "related", "regarding",
}


def normalize_word(word: str) -> str:
    word = word.lower()

    if len(word) > 5 and word.endswith("ies"):
        return word[:-3] + "y"

    if len(word) > 5 and word.endswith("s"):
        return word[:-1]

    return word


def tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z0-9]+", text.lower())

    return {
        normalize_word(word)
        for word in words
        if len(word) > 2
    }


def search_legal_sections(
    db: Session,
    query: str,
    limit: int = 10,
    document_type: str | None = None,
) -> list[dict]:

    query = query.strip()

    if not query:
        return []

    if limit < 1:
        raise ValueError("limit must be at least 1")

    raw_keywords = re.findall(r"[a-zA-Z0-9]+", query.lower())

    keywords = list(dict.fromkeys(
        normalize_word(word)
        for word in raw_keywords
        if len(word) > 2 and word not in STOPWORDS
    ))

    if not keywords:
        return []

    statement = (
        select(LegalSection)
        .options(joinedload(LegalSection.document))
        .join(
            LegalDocument,
            LegalSection.document_id == LegalDocument.id,
        )
        .where(
            LegalSection.node_type.in_(
                ["section", "rule", "document"]
            )
        )
    )

    if document_type:
        statement = statement.where(
            LegalDocument.document_type == document_type
        )

    conditions = []

    for keyword in keywords:
        search_term = keyword[:-1] if keyword.endswith("y") else keyword
        pattern = f"%{search_term}%"

        conditions.append(
            or_(
                LegalSection.title.ilike(pattern),
                LegalSection.full_text.ilike(pattern),
                LegalSection.section_number.ilike(pattern),
            )
        )

    statement = statement.where(or_(*conditions))

    candidates = db.scalars(statement).unique().all()

    query_tokens = set(keywords)
    query_text = " ".join(keywords)

    ranked_results = []

    for section in candidates:
        title_tokens = tokenize(section.title or "")
        text_tokens = tokenize(section.full_text or "")

        score = 0

        for keyword in query_tokens:
            if keyword in title_tokens:
                score += 15

            if keyword in text_tokens:
                score += 4

        if query_tokens.intersection(title_tokens):
            score += 8

        if "personal" in query_tokens and "data" in query_tokens:
            if "personal" in text_tokens and "data" in text_tokens:
                score += 12

        if "penalty" in query_tokens:
            if "penalty" in title_tokens or "penalty" in text_tokens:
                score += 20

        if "protect" in query_tokens:
            if "protect" in title_tokens or "protect" in text_tokens:
                score += 15

        if "failure" in raw_keywords:
            if "failure" in title_tokens or "failure" in text_tokens:
                score += 15

        if (
            "significant" not in query_tokens
            and "significant" in title_tokens
        ):
            score -= 20

        if score > 0:
            ranked_results.append((score, section))

    ranked_results.sort(
        key=lambda item: (
            item[0],
            item[1].display_order,
        ),
        reverse=True,
    )

    matches = []

    for score, section in ranked_results[:limit]:
        document = section.document

        matches.append({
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
            "relevance_score": score,
        })

    return matches
