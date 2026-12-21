import pytest

from app.services.research_service import ResearchService


@pytest.fixture
def source_context():
    return [
        {"source_id": "S1"},
        {"source_id": "S2"},
    ]


@pytest.fixture
def selected_sources():
    return [
        {
            "document_title": "Digital Personal Data Protection Act",
            "document_type": "act",
            "section_number": "4",
            "node_type": "section",
            "title": "Grounds for processing personal data",
            "page_start": 5,
            "page_end": 6,
            "source_filename": "dpdp_act.pdf",
        },
        {
            "document_title": "Information Technology Act",
            "document_type": "act",
            "section_number": "43A",
            "node_type": "section",
            "title": "Compensation for failure to protect data",
            "page_start": 12,
            "page_end": 13,
            "source_filename": "it_act.pdf",
        },
    ]


def test_valid_citation_is_accepted(source_context, selected_sources):
    result = ResearchService._validate_citations(
        "Personal data processing is regulated [S1].",
        source_context,
        selected_sources,
    )

    assert result["valid"] is True
    assert result["reason"] is None
    assert len(result["citations"]) == 1
    assert result["citations"][0]["source_id"] == "S1"
    assert result["citations"][0]["section_number"] == "4"


def test_multiple_valid_citations_are_accepted(
    source_context, selected_sources
):
    result = ResearchService._validate_citations(
        "The relevant provisions are [S1] and [S2].",
        source_context,
        selected_sources,
    )

    assert result["valid"] is True
    assert len(result["citations"]) == 2
    assert [item["source_id"] for item in result["citations"]] == [
        "S1", "S2"
    ]


def test_duplicate_citations_are_deduplicated(
    source_context, selected_sources
):
    result = ResearchService._validate_citations(
        "The provision [S1] is relevant [S1].",
        source_context,
        selected_sources,
    )

    assert result["valid"] is True
    assert len(result["citations"]) == 1


def test_citation_matching_is_case_insensitive(
    source_context, selected_sources
):
    result = ResearchService._validate_citations(
        "Relevant provision [s1].",
        source_context,
        selected_sources,
    )

    assert result["valid"] is True
    assert result["citations"][0]["source_id"] == "S1"


def test_missing_citation_is_rejected(source_context, selected_sources):
    result = ResearchService._validate_citations(
        "This answer contains no source citation.",
        source_context,
        selected_sources,
    )

    assert result["valid"] is False
    assert result["reason"] == "No source ID citations were provided."
    assert result["citations"] == []


def test_unknown_source_id_is_rejected(
    source_context, selected_sources
):
    result = ResearchService._validate_citations(
        "This claim refers to [S3].",
        source_context,
        selected_sources,
    )

    assert result["valid"] is False
    assert "Invalid source IDs" in result["reason"]
    assert result["citations"] == []


def test_mixed_valid_and_invalid_ids_are_rejected(
    source_context, selected_sources
):
    result = ResearchService._validate_citations(
        "Sources [S1] and [S99] support this.",
        source_context,
        selected_sources,
    )

    assert result["valid"] is False
    assert result["citations"] == []


def test_empty_sources_return_insufficient_sources_refusal():
    result = ResearchService._insufficient_sources_response(
        "Explain an unsupported legal topic.",
        [],
    )

    assert result["status"] == "insufficient_sources"
    assert result["citations"] == []
    assert result["sources"] == []
    assert result["closest_sections"] == []
    assert "cannot provide a reliable legal answer" in result["answer"].lower()
    assert "No matching sections were found" in result["answer"]


def test_refusal_preserves_original_question():
    question = "Explain an unsupported legal topic."

    result = ResearchService._insufficient_sources_response(
        question,
        [],
    )

    assert result["question"] == question


def test_empty_retrieval_has_no_support():
    assert ResearchService._has_retrieval_support(
        "What does data protection mean?",
        [],
    ) is False


def test_unrelated_question_has_no_retrieval_support():
    sources = [
        {
            "document_title": "Digital Personal Data Protection Act",
            "title": "Grounds for processing personal data",
            "section_number": "4",
            "full_text": "Personal data processing requires lawful grounds.",
        }
    ]

    assert ResearchService._has_retrieval_support(
        "Explain the history of ancient architecture.",
        sources,
    ) is False
