
from app.database.connection import SessionLocal
from app.retrieval.search import search_legal_sections

question = "What penalties apply to significant breaches of personal data?"

db = SessionLocal()

try:
    results = search_legal_sections(
        db=db,
        query=question,
        limit=10,
    )

    print("\nRETRIEVAL RELEVANCE REPORT")
    print("=" * 75)

    for index, item in enumerate(results, start=1):
        print(
            f"\nRank: {index}"
            f"\nScore: {item['relevance_score']}"
            f"\nDocument: {item['document_title']}"
            f"\nType: {item['node_type']}"
            f"\nNumber: {item['section_number']}"
            f"\nTitle: {item['title']}"
        )

finally:
    db.close()
