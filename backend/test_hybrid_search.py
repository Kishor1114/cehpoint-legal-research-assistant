
from app.database.connection import SessionLocal
from app.retrieval.hybrid_search import hybrid_search_legal_sections


def main():

    db = SessionLocal()

    questions = [
        "What should an organisation do to protect personal information?",
        "What penalties apply for failure to maintain reasonable security safeguards?",
        "What are the obligations of a Data Fiduciary?",
    ]

    try:
        for question in questions:

            print("\n" + "=" * 75)
            print("QUESTION:", question)
            print("=" * 75)

            results = hybrid_search_legal_sections(
                db=db,
                query=question,
                limit=10,
                candidate_limit=30,
            )

            for index, result in enumerate(results, start=1):

                print(
                    f"\n{index}. {result['document_title']} "
                    f"| {result['node_type']}: {result['section_number']}"
                )

                print("Title:", result["title"])
                print("Hybrid score:", round(result["relevance_score"], 5))
                print("Keyword rank:", result["keyword_rank"])
                print("Semantic rank:", result["semantic_rank"])
                print("Matched chunks:", len(result["matched_chunks"]))

    finally:
        db.close()


if __name__ == "__main__":
    main()
