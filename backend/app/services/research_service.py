
import json
import re

from app.retrieval.search import search_legal_sections
from app.services.llm_service import GroqService
from app.database.models import LegalDocument, LegalSection


SYSTEM_PROMPT = """
You are Cehpoint Legal Research Assistant, an Indian legal research assistant.

Answer using ONLY the supplied legal source material.

STRICT RULES:

1. Never invent laws, sections, rules, dates, penalties, or interpretations.
2. Every legal claim must have a citation:
   [Document Title, Section/Rule Number, Page Number].
3. Cite only sources actually supplied in the context.
4. Distinguish Acts from Rules.
5. Distinguish compensation from monetary penalties.
6. If sources are insufficient, explicitly say so.
7. Never claim a provision is currently in force unless commencement
   is established by supplied sources.
8. Do not provide a definitive legal opinion.
9. Reproduce monetary amounts exactly as written.
10. Schedule amounts are maximum possible penalties, not automatic fines.
11. Explain statutory conditions under Section 33 when discussing
    DPDP Act penalties.
12. Never claim a provision is missing if it appears in the supplied
    source material.
13. Never cite a section or rule that was not supplied.
14. Distinguish historical statutory text from operative legal status.
15. Do not assume an amendment has commenced merely because it appears
    in an amending Act.
16. When Section 44 of the DPDP Act is supplied, explain that it
    provides for omission of Section 43A of the IT Act.
17. When Section 8(5), Section 33 and the Schedule are supplied,
    identify the relevant Schedule entry for failure to take
    reasonable security safeguards.
18. Do not combine or calculate different penalty amounts.
19. Do not describe Rules as currently applicable unless commencement
    is established by supplied sources.
20. Keep answers structured, relevant and concise.

Use only the exact source context provided.
"""


class ResearchService:

    MAX_CONTEXT_CHARS = 14000
    MAX_SOURCE_CHARS = 5000

    def __init__(self):
        self.llm = GroqService()

    @staticmethod
    def _make_source(document, section):
        return {
            "section_id": section.id,
            "section_number": section.section_number,
            "node_type": section.node_type,
            "title": section.title,
            "full_text": section.full_text or "",
            "page_start": section.page_start,
            "page_end": section.page_end,
            "document_id": document.id,
            "document_title": document.title,
            "short_title": document.short_title,
            "document_type": document.document_type,
            "version": document.version,
            "source_filename": document.source_filename,
            "relevance_score": 100,
        }

    @staticmethod
    def _find_document(db, title):
        return (
            db.query(LegalDocument)
            .filter(LegalDocument.title == title)
            .first()
        )

    def _add_required_source(
        self,
        db,
        sources,
        document_title,
        section_number,
        node_type=None,
    ):
        document = self._find_document(db, document_title)

        if not document:
            return

        existing = any(
            source["document_title"] == document_title
            and source["section_number"] == section_number
            for source in sources
        )

        if existing:
            return

        query = db.query(LegalSection).filter(
            LegalSection.document_id == document.id,
            LegalSection.section_number == section_number,
        )

        if node_type:
            query = query.filter(
                LegalSection.node_type == node_type
            )

        section = query.first()

        if section:
            sources.append(
                self._make_source(document, section)
            )

    def _add_dpdp_schedule(self, db, sources):
        document_title = "Digital Personal Data Protection Act, 2023"

        document = self._find_document(db, document_title)

        if not document:
            return

        exists = any(
            source["document_title"] == document_title
            and source["node_type"] == "schedule"
            for source in sources
        )

        if exists:
            return

        schedule = (
            db.query(LegalSection)
            .filter(
                LegalSection.document_id == document.id,
                LegalSection.node_type == "schedule",
                LegalSection.section_number == "SCHEDULE",
            )
            .first()
        )

        if schedule:
            sources.append(
                self._make_source(document, schedule)
            )

    @staticmethod
    def _is_penalty_query(question):
        keywords = {
            "penalty", "penalties", "fine", "fines",
            "punishment", "monetary", "maximum amount",
            "compensation", "how much",
        }

        words = set(re.findall(r"[a-z]+", question.lower()))

        return bool(words.intersection(keywords))

    @staticmethod
    def _is_comparison_query(question):
        question = question.lower()

        return (
            "it act" in question
            and (
                "dpdp" in question
                or "digital personal data protection" in question
            )
        )

    @staticmethod
    def _is_data_fiduciary_query(question):
        question = question.lower()

        return (
            "data fiduciary" in question
            or "data fiduciaries" in question
        )

    @staticmethod
    def _is_dpdp_query(question):
        question = question.lower()

        return (
            "dpdp" in question
            or "digital personal data protection" in question
            or "personal data protection" in question
            or "data fiduciary" in question
        )

    def _retrieve_data_fiduciary_sources(self, db, sources):
        act = "Digital Personal Data Protection Act, 2023"
        rules = "Digital Personal Data Protection Rules, 2025"

        # Core and closely related Act provisions.
        for section_number in ["6", "7", "8", "9", "10"]:
            self._add_required_source(
                db,
                sources,
                act,
                section_number,
                node_type="section",
            )

        # Supporting Rules relevant to notices, contact details
        # and Significant Data Fiduciaries.
        for rule_number in ["3", "9", "13"]:
            self._add_required_source(
                db,
                sources,
                rules,
                rule_number,
                node_type="rule",
            )

    def _retrieve_penalty_sources(self, db, sources):
        act = "Digital Personal Data Protection Act, 2023"

        self._add_required_source(
            db, sources, act, "8", node_type="section"
        )

        self._add_required_source(
            db, sources, act, "33", node_type="section"
        )

        self._add_dpdp_schedule(db, sources)

    def _retrieve_comparison_sources(self, db, sources):
        it_act = "Information Technology Act, 2000"
        dpdp_act = "Digital Personal Data Protection Act, 2023"

        self._add_required_source(
            db, sources, it_act, "43A", node_type="section"
        )

        for section_number in ["8", "33", "44"]:
            self._add_required_source(
                db,
                sources,
                dpdp_act,
                section_number,
                node_type="section",
            )

        self._add_dpdp_schedule(db, sources)

    def _filter_comparison_sources(self, sources):
        allowed_sections = {
            ("Information Technology Act, 2000", "43A"),
            ("Digital Personal Data Protection Act, 2023", "8"),
            ("Digital Personal Data Protection Act, 2023", "33"),
            ("Digital Personal Data Protection Act, 2023", "44"),
            ("Digital Personal Data Protection Act, 2023", "SCHEDULE"),
            ("Digital Personal Data Protection Rules, 2025", "7"),
        }

        return [
            source for source in sources
            if (
                source["document_title"],
                source["section_number"],
            ) in allowed_sections
        ]

    def _build_source_context(self, sources):
        context = []
        remaining_chars = self.MAX_CONTEXT_CHARS

        # Keep the most relevant retrieved sources first.
        ordered_sources = sorted(
            sources,
            key=lambda source: source.get("relevance_score", 0),
            reverse=True,
        )

        for index, source in enumerate(ordered_sources, start=1):

            if remaining_chars <= 0:
                break

            text = source["full_text"] or ""

            allowed_chars = min(
                self.MAX_SOURCE_CHARS,
                remaining_chars,
            )

            if len(text) > allowed_chars:
                text = text[:allowed_chars] + "\n[Source text truncated]"

            item = {
                "source_id": index,
                "document": source["document_title"],
                "document_type": source["document_type"],
                "section_number": source["section_number"],
                "node_type": source["node_type"],
                "title": source["title"],
                "pages": {
                    "start": source["page_start"],
                    "end": source["page_end"],
                },
                "text": text,
            }

            context.append(item)
            remaining_chars -= len(text)

        return context, ordered_sources[:len(context)]

    def answer_question(
        self,
        db,
        question: str,
        limit: int = 5,
    ) -> dict:

        question = question.strip()

        if not question:
            raise ValueError("Question cannot be empty.")

        sources = search_legal_sections(
            db=db,
            query=question,
            limit=limit,
        )

        is_penalty_query = self._is_penalty_query(question)
        is_comparison = self._is_comparison_query(question)
        is_fiduciary = self._is_data_fiduciary_query(question)
        is_dpdp = self._is_dpdp_query(question)

        # Targeted retrieval for Data Fiduciary questions.
        if is_fiduciary:
            self._retrieve_data_fiduciary_sources(
                db, sources
            )

        # Targeted retrieval for DPDP penalty questions.
        if is_penalty_query and is_dpdp:
            self._retrieve_penalty_sources(
                db, sources
            )

        # Retrieve specific provisions for IT Act vs DPDP comparisons.
        if is_comparison:
            self._retrieve_comparison_sources(
                db, sources
            )

            sources = self._filter_comparison_sources(
                sources
            )

        if not sources:
            return {
                "question": question,
                "answer": (
                    "I could not find relevant provisions in the "
                    "available legal corpus. Please try a more "
                    "specific question."
                ),
                "citations": [],
                "sources": [],
                "status": "insufficient_sources",
            }

        source_context, selected_sources = (
            self._build_source_context(sources)
        )

        user_prompt = f"""
LEGAL QUESTION:
{question}

AVAILABLE LEGAL SOURCE MATERIAL:
{json.dumps(source_context, ensure_ascii=False)}

Answer using only the source material above.

Important instructions:
- Cite every legal claim using the exact document, section/rule
  and page supplied.
- Never cite a provision that is absent from the supplied context.
- If a relevant provision is not supplied, say that it was not
  retrieved; do not claim that it is absent from the legal corpus.
- Explain commencement limitations wherever relevant.
- Do not claim that a Rule is currently in force unless the
  supplied sources establish its commencement.
- For penalty questions, explain Section 33 and the relevant
  Schedule entry when supplied.
- For comparison questions, distinguish historical text from
  operative legal status.
- Keep the answer focused on the question.
"""

        answer = self.llm.generate_answer(
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

        citations = []

        for index, source in enumerate(
            selected_sources, start=1
        ):
            citations.append({
                "source_id": index,
                "document_title": source["document_title"],
                "document_type": source["document_type"],
                "section_number": source["section_number"],
                "node_type": source["node_type"],
                "title": source["title"],
                "page_start": source["page_start"],
                "page_end": source["page_end"],
                "source_filename": source["source_filename"],
            })

        return {
            "question": question,
            "answer": answer,
            "citations": citations,
            "sources": source_context,
            "status": "success",
        }
