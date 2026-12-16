
from app.database.connection import SessionLocal
from app.retrieval.search import search_legal_sections

queries = [
    "What penalties apply to significant breaches of personal data?",
    "What are the obligations of a data fiduciary?",
    "What compensation applies when a company fails to protect sensitive personal data?",
]

db = SessionLocal()

try:
    for query in queries:
        print("\n" + "=" * 75)
        print("QUERY:", query)

        results = search_legal_sections(
            db=db,
            query=query,
            limit=5,
        )

        for index, result in enumerate(results, start=1):
            print(
                f"{index}. {result['document_title']} | "
                f"{result['node_type']} {result['section_number']} | "
                f"{result['title']} | "
                f"Score: {result['relevance_score']}"
            )

finally:
    db.close()
