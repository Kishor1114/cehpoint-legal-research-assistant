
from app.database.connection import SessionLocal
from app.retrieval.vector_search import build_vector_index


def main():

    db = SessionLocal()

    try:
        print("Building legal document vector index...")
        print("The embedding model may download on its first run.")

        result = build_vector_index(db)

        print("\nVECTOR INDEX RESULT")
        print("===================")

        for key, value in result.items():
            print(f"{key}: {value}")

    except Exception as exc:
        print("\nVECTOR INDEX FAILED")
        print(str(exc))
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
