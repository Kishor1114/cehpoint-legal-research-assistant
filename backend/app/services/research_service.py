
import json
import re

from app.database.models import LegalDocument, LegalSection
from app.retrieval.hybrid_search import hybrid_search_legal_sections
from app.services.llm_service import GroqService


SYSTEM_PROMPT = """
You are Cehpoint Legal Research Assistant, an Indian legal research assistant.

Use ONLY the supplied legal source material and application-provided
commencement qualifications.

MANDATORY RULES:

1. Never invent laws, provisions, rules, penalties, dates or interpretations.
2. Every legal claim must have a citation such as [S1].
3. Cite only source IDs supplied in the context.
4. Each citation must support the claim immediately before it.
5. Never invent source IDs or cite a source for content it does not contain.
6. Never use one source ID to refer to a different provision.
7. Distinguish Acts, Rules, amendments and historical statutory text.
8. Distinguish compensation from monetary penalties.
9. Never claim a provision is currently in force unless the supplied
   sources establish its commencement.
10. Never describe unverified statutory text as a confirmed current duty.
11. Never describe a future provision as a current legal requirement.
12. Follow the application-provided commencement qualification exactly.
13. Do not contradict commencement qualifications.
14. Do not assume an amendment has commenced merely because it appears
    in an amending Act.
15. When DPDP Act Section 44(2)(a) is supplied, explain that it provides
    for omission of IT Act Section 43A, without assuming that omission
    has commenced.
16. Do not introduce penalty information unless the question asks about
    penalties or it is directly necessary to answer the question.
17. Do not invent practical recommendations and attribute them to law.
    Clearly distinguish practical suggestions from statutory text.
18. If the retrieved material does not support an answer, say so.
19. Do not claim a provision is absent if it appears in the supplied text.
20. Do not calculate or combine different penalty amounts.
21. Keep answers focused, structured and concise.

IMPORTANT WORDING:

- For provisions whose commencement is unverified, use:
  "The supplied statutory text states..."
  "The available sources do not establish its operative status."

- For future provisions, use:
  "Scheduled provision"
  "Preparation for a future requirement"

- For provisions whose commencement is established by the supplied
  notification, explain the established commencement date.

- Never use "currently required", "must comply" or "current legal duty"
  for a provision whose operative status is unverified.

- Practical security recommendations may be presented separately
  as general good practices, not as confirmed statutory duties.

Use only the exact source context provided.
"""


class ResearchService:

    MAX_CONTEXT_CHARS = 14000
    MAX_SOURCE_CHARS = 5000

    DPDP_ACT = "Digital Personal Data Protection Act, 2023"
    DPDP_RULES = "Digital Personal Data Protection Rules, 2025"
    IT_ACT = "Information Technology Act, 2000"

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
            "relevance_score": 0,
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

        exists = any(
            source["document_title"] == document_title
            and source["section_number"] == section_number
            and (
                node_type is None
                or source["node_type"] == node_type
            )
            for source in sources
        )

        if exists:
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
            sources.append(self._make_source(document, section))

    def _add_dpdp_schedule(self, db, sources):
        document = self._find_document(db, self.DPDP_ACT)

        if not document:
            return

        exists = any(
            source["document_title"] == self.DPDP_ACT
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
            sources.append(self._make_source(document, schedule))

    @staticmethod
    def _is_penalty_query(question):
        keywords = {
            "penalty",
            "penalties",
            "fine",
            "fines",
            "punishment",
            "monetary",
            "compensation",
            "maximum amount",
            "how much",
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

        return any(phrase in question for phrase in [
            "dpdp",
            "digital personal data protection",
            "personal data protection",
            "personal information",
            "data fiduciary",
        ])

    @staticmethod
    def _is_security_query(question):
        question = question.lower()

        keywords = {
            "security",
            "secure",
            "cybersecurity",
            "cyber security",
            "security safeguards",
            "reasonable security",
            "data breach",
            "personal data breach",
            "unauthorised access",
            "unauthorized access",
            "encryption",
            "obfuscation",
            "masking",
            "malware",
            "computer contaminant",
        }

        return any(
            keyword in question
            for keyword in keywords
        )

    @staticmethod
    def _has_dpdp_sources(sources):
        return any(
            "Digital Personal Data Protection" in
            source.get("document_title", "")
            for source in sources
        )

    @staticmethod
    def _commencement_notice(sources):
        if not ResearchService._has_dpdp_sources(sources):
            return ""

        has_rules = any(
            source.get("document_type") == "rules"
            for source in sources
        )

        has_act = any(
            source.get("document_type") == "act"
            and source.get("document_title") == ResearchService.DPDP_ACT
            for source in sources
        )

        notices = []

        if has_rules:
            notices.append(
                "DPDP RULES COMMENCEMENT QUALIFICATION:\n"
                "The uploaded DPDP Rules, 2025 notification specifies "
                "staggered commencement:\n"
                "- Rules 1, 2 and 17 to 21 commenced on publication "
                "(13 November 2025).\n"
                "- Rule 4 was scheduled to commence one year after "
                "publication (13 November 2026). That scheduled date "
                "has passed as of 22 December 2026. The available "
                "corpus does not establish whether a later notification "
                "changed its commencement position.\n"
                "- Rules 3, 5 to 16, 22 and 23 are scheduled to commence "
                "eighteen months after publication (13 May 2027).\n"
                "- Therefore Rules 6 and 9 are future provisions as of "
                "22 December 2026 under the uploaded notification.\n"
                "- Do not describe Rules 6 or 9 as current operative "
                "requirements. They may be discussed as scheduled "
                "provisions and preparation topics only.\n"
                "These conclusions are based on the uploaded notification "
                "and do not establish whether a subsequent official "
                "notification changed the commencement position."
            )

        if has_act:
            notices.append(
                "DPDP ACT COMMENCEMENT QUALIFICATION:\n"
                "The available corpus does not contain the complete "
                "commencement notification needed to establish the "
                "operative status of individual DPDP Act provisions.\n"
                "Describe supplied Act provisions as statutory text.\n"
                "Do not describe them as confirmed current legal duties "
                "or assert that an individual provision is in force."
            )

        has_it_act = any(
            source.get("document_title") == ResearchService.IT_ACT
            for source in sources
        )

        has_section_43a = any(
            source.get("document_title") == ResearchService.IT_ACT
            and source.get("section_number") == "43A"
            for source in sources
        )

        has_section_44 = any(
            source.get("document_title") == ResearchService.DPDP_ACT
            and source.get("section_number") == "44"
            for source in sources
        )

        if has_it_act and has_section_43a:
            notice = (
                "IT ACT SECTION 43A QUALIFICATION:\n"
                "The supplied Section 43A text may be described as "
                "statutory text in the uploaded IT Act document.\n"
                "The available corpus does not establish its current "
                "operative status."
            )

            if has_section_44:
                notice += (
                    " DPDP Act Section 44(2)(a) provides for omission "
                    "of Section 43A, but the commencement status of "
                    "that amendment is not established by the corpus."
                )

            notice += (
                " Do not assert that Section 43A is currently enforceable "
                "or definitively repealed."
            )

            notices.append(notice)

        return "\n\n".join(notices)

    def _retrieve_data_fiduciary_sources(self, db, sources):
        for section_number in ["6", "7", "8", "9", "10"]:
            self._add_required_source(
                db,
                sources,
                self.DPDP_ACT,
                section_number,
                node_type="section",
            )

    def _retrieve_penalty_sources(self, db, sources):
        for section_number in ["8", "33"]:
            self._add_required_source(
                db,
                sources,
                self.DPDP_ACT,
                section_number,
                node_type="section",
            )

        self._add_dpdp_schedule(db, sources)

    def _retrieve_comparison_sources(self, db, sources):
        self._add_required_source(
            db,
            sources,
            self.IT_ACT,
            "43A",
            node_type="section",
        )

        for section_number in ["8", "33", "44"]:
            self._add_required_source(
                db,
                sources,
                self.DPDP_ACT,
                section_number,
                node_type="section",
            )

        self._add_dpdp_schedule(db, sources)

    def _retrieve_security_sources(self, db, sources):
        self._add_required_source(
            db,
            sources,
            self.DPDP_ACT,
            "8",
            node_type="section",
        )

        self._add_required_source(
            db,
            sources,
            self.DPDP_RULES,
            "6",
            node_type="rule",
        )

        self._add_required_source(
            db,
            sources,
            self.IT_ACT,
            "43A",
            node_type="section",
        )

    def _filter_security_sources(self, sources):
        allowed = {
            (self.DPDP_ACT, "8", "section"),
            (self.DPDP_RULES, "6", "rule"),
            (self.IT_ACT, "43A", "section"),
        }

        filtered = [
            source for source in sources
            if (
                source["document_title"],
                source["section_number"],
                source["node_type"],
            ) in allowed
        ]

        order = {
            (self.DPDP_ACT, "8", "section"): 0,
            (self.DPDP_RULES, "6", "rule"): 1,
            (self.IT_ACT, "43A", "section"): 2,
        }

        return sorted(
            filtered,
            key=lambda source: order.get(
                (
                    source["document_title"],
                    source["section_number"],
                    source["node_type"],
                ),
                999,
            ),
        )

    def _filter_penalty_sources(self, sources):
        allowed = {
            (self.DPDP_ACT, "8", "section"),
            (self.DPDP_ACT, "33", "section"),
            (self.DPDP_ACT, "SCHEDULE", "schedule"),
        }

        return [
            source for source in sources
            if (
                source["document_title"],
                source["section_number"],
                source["node_type"],
            ) in allowed
        ]

    def _filter_comparison_sources(self, sources):
        allowed = {
            (self.IT_ACT, "43A"),
            (self.DPDP_ACT, "8"),
            (self.DPDP_ACT, "33"),
            (self.DPDP_ACT, "44"),
            (self.DPDP_ACT, "SCHEDULE"),
        }

        return [
            source for source in sources
            if (
                source["document_title"],
                source["section_number"],
            ) in allowed
        ]

    @staticmethod
    def _deduplicate_sources(sources):
        unique = []
        seen = set()

        for source in sources:
            key = (
                source["document_id"],
                source["section_id"],
            )

            if key not in seen:
                seen.add(key)
                unique.append(source)

        return unique

    def _build_source_context(self, sources):
        context = []
        selected_sources = []
        remaining_chars = self.MAX_CONTEXT_CHARS

        for source in sources:
            if remaining_chars <= 0:
                break

            text = source["full_text"] or ""

            allowed_chars = min(
                self.MAX_SOURCE_CHARS,
                remaining_chars,
            )

            if len(text) > allowed_chars:
                text = text[:allowed_chars] + "\n[Source text truncated]"

            source_id = f"S{len(context) + 1}"

            context.append({
                "source_id": source_id,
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
            })

            selected_sources.append(source)
            remaining_chars -= len(text)

        return context, selected_sources

    @staticmethod
    def _validate_citations(answer, source_context, selected_sources):
        citation_ids = re.findall(
            r"\[S(\d+)\]",
            answer,
            flags=re.IGNORECASE,
        )

        valid_ids = {
            int(source["source_id"][1:])
            for source in source_context
        }

        if not citation_ids:
            return {
                "valid": False,
                "reason": "No source ID citations were provided.",
                "citations": [],
            }

        cited_ids = list(dict.fromkeys(
            int(value) for value in citation_ids
        ))

        invalid_ids = [
            value for value in cited_ids
            if value not in valid_ids
        ]

        if invalid_ids:
            return {
                "valid": False,
                "reason": f"Invalid source IDs: {invalid_ids}",
                "citations": [],
            }

        source_lookup = {
            int(item["source_id"][1:]): source
            for item, source in zip(
                source_context,
                selected_sources,
            )
        }

        citations = []

        for source_id in cited_ids:
            source = source_lookup[source_id]

            citations.append({
                "source_id": f"S{source_id}",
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
            "valid": True,
            "reason": None,
            "citations": citations,
        }

    @staticmethod
    def _has_retrieval_support(question, sources):
        if not sources:
            return False

        question_lower = question.lower()

        provision_match = re.search(
            r"\b(?:section|rule)\s+(\d+[a-z]?)\b",
            question_lower,
        )

        if provision_match:
            requested_number = provision_match.group(1).upper()

            requested_type = (
                "section"
                if "section" in provision_match.group(0).lower()
                else "rule"
            )

            if any(
                str(source.get("section_number", "")).upper()
                == requested_number
                and source.get("node_type") == requested_type
                for source in sources
            ):
                return True

        legal_topic_phrases = [
            "personal data",
            "personal information",
            "data protection",
            "data fiduciary",
            "data fiduciaries",
            "data principal",
            "data processor",
            "digital personal data",
            "privacy",
            "consent",
            "data breach",
            "personal data breach",
            "security safeguards",
            "reasonable security",
            "cyber security",
            "cybersecurity",
            "information technology act",
            "it act",
            "dpdp",
            "electronic records",
            "electronic contract",
            "electronic contracts",
            "electronic signature",
            "computer resource",
            "computer system",
            "computer network",
            "sensitive personal data",
            "intermediary",
            "intermediaries",
            "social media intermediary",
            "significant social media intermediary",
            "due diligence",
            "grievance",
            "grievance redressal",
            "grievance appellate committee",
            "oversight mechanism",
            "publisher",
            "news and current affairs",
            "online curated content",
            "exemption from liability",
            "safe harbour",
            "personation",
            "cheating",
            "tampering",
            "unauthorized access",
            "unauthorised access",
            "damage to computer",
            "computer source code",
            "electronic authentication",
            "validity of contracts",
            "data retention",
            "information disclosure",
            "specified purpose",
            "purpose is no longer being served",
            "no longer being served",
            "retention period",
            "retention of personal data",
            "deletion of personal data",
            "erasure of personal data",
        ]

        question_topics = [
            phrase
            for phrase in legal_topic_phrases
            if phrase in question_lower
        ]

        if not question_topics:
            return False

        corpus_text = " ".join(
            " ".join([
                source.get("document_title") or "",
                source.get("title") or "",
                str(source.get("section_number") or ""),
                source.get("full_text") or "",
            ])
            for source in sources
        ).lower()

        return any(
            phrase in corpus_text
            for phrase in question_topics
        )

    @staticmethod
    def _closest_sections(sources, limit=5):
        closest = []
        seen = set()

        for source in sources:
            key = (
                source.get("document_id"),
                source.get("section_id"),
            )

            if key in seen:
                continue

            seen.add(key)

            closest.append({
                "document_title": source.get("document_title"),
                "section_number": source.get("section_number"),
                "node_type": source.get("node_type"),
                "title": source.get("title"),
                "page_start": source.get("page_start"),
                "page_end": source.get("page_end"),
                "relevance_score": source.get("relevance_score", 0),
            })

            if len(closest) >= limit:
                break

        return closest

    @staticmethod
    def _insufficient_sources_response(question, sources):
        closest = ResearchService._closest_sections(sources)

        answer = (
            "I cannot provide a reliable legal answer because the "
            "available retrieved material does not sufficiently "
            "establish the information requested."
        )

        if closest:
            answer += (
                "\n\n**Closest sections found (not verified as "
                "supporting the question):**"
            )

            for item in closest:
                answer += (
                    f"\n- {item['document_title']} — "
                    f"{item['node_type']} {item['section_number']}: "
                    f"{item['title'] or 'Untitled provision'}"
                )
        else:
            answer += (
                "\n\nNo matching sections were found in the "
                "available legal corpus."
            )

        return {
            "question": question,
            "answer": answer,
            "citations": [],
            "sources": [],
            "closest_sections": closest,
            "status": "insufficient_sources",
        }

    def _repair_uncited_answer(
        self,
        question,
        original_answer,
        source_context,
        commencement_notice,
    ):
        repair_prompt = f"""
The previous generated answer failed citation validation.

You must now produce a fresh, concise answer to the legal question.

LEGAL QUESTION:
{question}

AVAILABLE LEGAL SOURCE MATERIAL:
{json.dumps(source_context, ensure_ascii=False)}

APPLICATION-PROVIDED COMMENCEMENT QUALIFICATION:
{commencement_notice or "No additional commencement qualification is available."}

PREVIOUS ANSWER:
{original_answer}

MANDATORY CITATION REQUIREMENTS:

1. Every factual legal statement must have an inline citation.
2. Use the exact source ID format, such as [S1] or [S2].
3. The source ID must exist in the supplied source material.
4. Rule 13 is identified by [S1] if the supplied source mapping
   identifies Rule 13 as S1. Do not assume this mapping unless
   it is actually present in the supplied context.
5. Cite the exact provision that supports each statement.
6. Do not invent or interchange source IDs.
7. Do not make unsupported claims about current legal status.
8. Do not add facts absent from the supplied statutory text.
9. If the sources do not support an answer, state that limitation.
10. Return only the corrected answer in Markdown.
11. Do not explain the citation failure.
12. Do not omit citations.

Before responding, verify that every legal claim has a citation.
"""

        return self.llm.generate_answer(
            system_prompt=SYSTEM_PROMPT,
            user_prompt=repair_prompt,
        )

    def answer_question(self, db, question: str, limit: int = 5) -> dict:
        question = question.strip()

        if not question:
            raise ValueError("Question cannot be empty.")

        retrieved_sources = hybrid_search_legal_sections(
            db=db,
            query=question,
            limit=limit,
            candidate_limit=30,
        )

        sources = list(retrieved_sources)

        is_penalty = self._is_penalty_query(question)
        is_comparison = self._is_comparison_query(question)
        is_fiduciary = self._is_data_fiduciary_query(question)
        is_dpdp = self._is_dpdp_query(question)
        is_security = self._is_security_query(question)

        if is_fiduciary:
            self._retrieve_data_fiduciary_sources(db, sources)

        if is_penalty and is_dpdp:
            self._retrieve_penalty_sources(db, sources)

        if is_comparison:
            self._retrieve_comparison_sources(db, sources)
            sources = self._filter_comparison_sources(sources)

        elif is_penalty and is_dpdp:
            sources = self._filter_penalty_sources(sources)

        elif is_security:
            self._retrieve_security_sources(db, sources)

        sources = self._deduplicate_sources(sources)
        retrieved_sources = self._deduplicate_sources(retrieved_sources)

        if not sources:
            return self._insufficient_sources_response(
                question,
                retrieved_sources,
            )

        if not self._has_retrieval_support(question, sources):
            return self._insufficient_sources_response(
                question,
                retrieved_sources,
            )

        source_context, selected_sources = self._build_source_context(
            sources
        )

        print("\n========== DAY 2 FINAL SOURCE CHECK ==========")

        for source in source_context:
            print("\n----------------------------------------")
            print("SOURCE ID:", source["source_id"])
            print("DOCUMENT:", source["document"])
            print("SECTION:", source["section_number"])
            print("NODE TYPE:", source["node_type"])
            print("TITLE:", source["title"])
            print("PAGES:", source["pages"])
            print("TEXT LENGTH:", len(source["text"]))
            print("TEXT START:")
            print(source["text"][:500])
            print("TEXT END:")
            print(source["text"][-500:])

        print("\n========== END SOURCE CHECK ==========\n")

        print("\n========== SOURCE CONTEXT SENT TO LLM ==========")

        for item in source_context:
            print("\n--------------------------------")
            print("SOURCE ID:", item["source_id"])
            print("DOCUMENT:", item["document"])
            print("SECTION:", item["section_number"])
            print("TITLE:", item["title"])
            print("PAGES:", item["pages"])
            print("TEXT LENGTH:", len(item["text"]))
            print("TEXT PREVIEW:")
            print(item["text"][:2500])

        print("\n===============================================")

        if not source_context:
            return self._insufficient_sources_response(
                question,
                retrieved_sources,
            )

        commencement_notice = self._commencement_notice(sources)

        user_prompt = f"""
LEGAL QUESTION:
{question}

AVAILABLE LEGAL SOURCE MATERIAL:
{json.dumps(source_context, ensure_ascii=False)}

IMPORTANT SOURCE ID MAPPING:
Each source ID identifies exactly one provision.
Do not interchange source IDs.
Use the document title, provision number and source text together
when deciding which ID supports a claim.

APPLICATION-PROVIDED COMMENCEMENT QUALIFICATION:
{commencement_notice or "No additional commencement qualification is available."}

ANSWER REQUIREMENTS:

1. Answer only the question asked.

2. Every legal claim must include an inline citation using the
   exact source ID format: [S1], [S2], [S3], etc.

3. Always use square brackets around source IDs.
   Correct: [S1]
   Incorrect: S1, (S1), {{S1}}, or Source 1.

4. Use the exact source ID belonging to the legal provision
   being discussed. Never interchange source IDs.

5. Cite each statutory obligation, legal explanation,
   commencement statement, and other factual legal claim
   with its supporting source ID.

6. Do not cite unrelated sources or invent source IDs.
   Use only IDs provided in AVAILABLE LEGAL SOURCE MATERIAL.

7. Do not introduce unrelated penalties or compensation.

8. Clearly separate statutory text from practical recommendations.
   Practical recommendations must be labelled as recommendations
   and must not be presented as statutory duties.

9. Do not describe unverified DPDP Act provisions as current duties.

10. Do not describe DPDP Rules 6 or 9 as current operative
    requirements.

11. If discussing DPDP Rules 6 or 9, explicitly identify them
    as scheduled provisions and follow the supplied commencement
    qualification.

12. If discussing IT Act Section 43A, follow its supplied
    commencement qualification.

13. Do not claim that a provision is currently in force unless
    the supplied source context establishes its commencement status.

14. If evidence is insufficient, clearly state what information
    is missing. Do not guess or invent legal requirements.

15. Do not use HTML tags or HTML line breaks.
    Use ordinary Markdown.

16. Before finalising the answer, verify that:
    - Every legal claim has an inline citation.
    - Every citation uses the exact [S#] format.
    - Every cited source ID exists in the supplied source material.
    - Each citation supports the claim it follows.
    - No unsupported legal claim has been introduced.

Use this answer structure when appropriate:

- What the supplied legal text says
- Commencement / operative status
- Practical recommendations (clearly labelled as recommendations)
- Limitations of the available sources

Do not add a penalty section unless the user asks about penalties.
"""

        answer = self.llm.generate_answer(
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

        print("\n========== RAW GENERATED ANSWER ==========")
        print(answer)
        print("==========================================")

        print("\n========== AVAILABLE SOURCE IDS ==========")
        print([item["source_id"] for item in source_context])
        print("==========================================")

        validation = self._validate_citations(
            answer=answer,
            source_context=source_context,
            selected_sources=selected_sources,
        )

        print("\n========== INITIAL CITATION VALIDATION ==========")
        print(validation)
        print("===============================================")

        if not validation["valid"]:
            print("\n========== CITATION REPAIR ATTEMPT ==========")

            answer = self._repair_uncited_answer(
                question=question,
                original_answer=answer,
                source_context=source_context,
                commencement_notice=commencement_notice,
            )

            print("\n========== REPAIRED ANSWER ==========")
            print(answer)
            print("=====================================")

            validation = self._validate_citations(
                answer=answer,
                source_context=source_context,
                selected_sources=selected_sources,
            )

            print("\n========== REPAIR CITATION VALIDATION ==========")
            print(validation)
            print("===============================================")

        if not validation["valid"]:
            return {
                "question": question,
                "answer": (
                    "I could not verify the citations in the generated "
                    "answer against the supplied legal sources. "
                    "Please retry the question."
                ),
                "citations": [],
                "sources": source_context,
                "status": "citation_validation_failed",
                "citation_validation": {
                    "valid": False,
                    "reason": validation["reason"],
                },
            }

        if commencement_notice:
            answer = (
                "**Important commencement qualification**\n\n"
                + commencement_notice
                + "\n\n---\n\n"
                + answer
            )

        return {
            "question": question,
            "answer": answer,
            "citations": validation["citations"],
            "sources": source_context,
            "status": "success",
            "citation_validation": {
                "valid": True,
                "reason": None,
            },
        }
