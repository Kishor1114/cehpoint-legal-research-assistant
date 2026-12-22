
import json
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

sys.path.insert(0, str(BACKEND_DIR))

from app.database.connection import SessionLocal
from app.services.research_service import ResearchService


QUESTIONS_FILE = BACKEND_DIR / "evaluation" / "questions.json"
OUTPUT_FILE = BACKEND_DIR / "evaluation" / "manual_review.json"

SELECTED_IDS = {
    1, 3, 5, 7, 9,
    11, 13, 15, 17, 19,
    21, 23, 25, 27, 29,
    31, 33, 35, 37, 39,
}

MAX_RETRIES = 2
RETRY_DELAY_SECONDS = 5


def save_results(results):
    OUTPUT_FILE.write_text(
        json.dumps(
            sorted(results, key=lambda item: item["id"]),
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def is_rate_limit_error(exc):
    message = str(exc).lower()

    return any(term in message for term in [
        "rate limit",
        "rate_limit_exceeded",
        "tokens per day",
        "too many requests",
        "429",
    ])


def main():
    questions = json.loads(
        QUESTIONS_FILE.read_text(encoding="utf-8")
    )

    selected_questions = [
        item for item in questions
        if item["id"] in SELECTED_IDS
    ]

    if len(selected_questions) != 20:
        raise ValueError(
            f"Expected 20 questions, found {len(selected_questions)}."
        )

    existing_results = {}

    if OUTPUT_FILE.exists():
        old_results = json.loads(
            OUTPUT_FILE.read_text(encoding="utf-8")
        )

        existing_results = {
            item["id"]: item
            for item in old_results
        }

        print(
            "Existing records loaded:",
            len(existing_results),
        )

    successful_ids = {
        item_id
        for item_id, record in existing_results.items()
        if record.get("status") == "success"
    }

    pending_questions = [
        item for item in selected_questions
        if item["id"] not in successful_ids
    ]

    results = list(existing_results.values())

    print("Already successful:", len(successful_ids))
    print("Questions remaining:", len(pending_questions))

    if not pending_questions:
        print("All selected questions are already successful.")
        return

    db = SessionLocal()
    service = ResearchService()

    try:
        for index, item in enumerate(pending_questions, start=1):
            question_id = item["id"]

            print(
                f"\n[{index}/{len(pending_questions)}] "
                f"Question ID: {question_id}"
            )
            print(item["question"])

            record = {
                "id": question_id,
                "category": item["category"],
                "question": item["question"],
                "expected_sources": item["expected_sources"],
            }

            for attempt in range(1, MAX_RETRIES + 1):
                try:
                    response = service.answer_question(
                        db=db,
                        question=item["question"],
                        limit=5,
                    )

                    record.update({
                        "status": response.get("status"),
                        "answer": response.get("answer"),
                        "citations": response.get("citations", []),
                        "sources": response.get("sources", []),
                        "citation_validation": response.get(
                            "citation_validation"
                        ),
                    })

                    print("Status:", record["status"])
                    print(
                        "Citations:",
                        len(record["citations"]),
                    )

                    break

                except Exception as exc:
                    record.update({
                        "status": "generation_error",
                        "error": str(exc),
                    })

                    print(
                        f"Attempt {attempt}/{MAX_RETRIES} failed:",
                        exc,
                    )

                    if is_rate_limit_error(exc):
                        print(
                            "\nGroq rate limit detected. "
                            "Stopping without further API requests."
                        )
                        break

                    if attempt < MAX_RETRIES:
                        time.sleep(RETRY_DELAY_SECONDS)

            existing_results[question_id] = record
            results = list(existing_results.values())

            save_results(results)

            if (
                record.get("status") == "generation_error"
                and is_rate_limit_error(
                    record.get("error", "")
                )
            ):
                break

    finally:
        db.close()

    results = sorted(
        existing_results.values(),
        key=lambda item: item["id"],
    )

    successful = sum(
        item.get("status") == "success"
        for item in results
    )

    failed = sum(
        item.get("status") != "success"
        for item in results
    )

    print("\n========== MANUAL REVIEW GENERATION ==========")
    print("Total questions:", len(results))
    print("Successful:", successful)
    print("Failed:", failed)
    print("Output:", OUTPUT_FILE)
    print("===============================================")


if __name__ == "__main__":
    main()
