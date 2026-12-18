
from app.database.connection import SessionLocal
from app.ingestion.chunking import build_section_chunks


def main():

    db = SessionLocal()

    try:
        result = build_section_chunks(db)

        print("\nCHUNKING COMPLETED")
        print("==================")
        print("Sections processed:", result["sections_processed"])
        print("Chunks created:", result["chunks_created"])

    except Exception as exc:
        print("CHUNKING FAILED:", str(exc))
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
