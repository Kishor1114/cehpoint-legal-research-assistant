
import json
from pathlib import Path
from collections import defaultdict

from app.database.connection import SessionLocal
from app.retrieval.hybrid_search import hybrid_search_legal_sections


BASE_DIR = Path(__file__).resolve().parent
QUESTIONS_FILE = BASE_DIR / "questions.json"
RESULTS_FILE = BASE_DIR / "results.json"

TOP_K = 5
CANDIDATE_LIMIT = 30


def normalize(value):
    return str(value).strip().lower()


def matches_expected(result, expected):
    return (
        result["document_id"] == expected["document_id"]
        and normalize(result["section_number"])
        == normalize(expected["reference_number"])
        and normalize(result["node_type"])
        == normalize(expected["reference_type"])
    )


def evaluate():
    with open(QUESTIONS_FILE, "r", encoding="utf-8") as file:
        questions = json.load(file)

    db = SessionLocal()

    results = []
    category_stats = defaultdict(
        lambda: {
            "total": 0,
            "hits": 0,
            "reciprocal_rank_sum": 0.0,
        }
    )

    total_hits = 0
    reciprocal_rank_sum = 0.0
    total_expected_sources = 0
    matched_expected_sources = 0

    try:
        for index, item in enumerate(questions, start=1):
            retrieved = hybrid_search_legal_sections(
                db=db,
                query=item["question"],
                limit=TOP_K,
                candidate_limit=CANDIDATE_LIMIT,
            )

            expected_sources = item["expected_sources"]

            first_rank = None
            matched_sources = []

            for expected in expected_sources:
                total_expected_sources += 1

                for rank, result in enumerate(retrieved, start=1):
                    if matches_expected(result, expected):
                        matched_sources.append(expected)
                        matched_expected_sources += 1

                        if first_rank is None or rank < first_rank:
                            first_rank = rank

                        break

            hit = first_rank is not None
            reciprocal_rank = (
                1 / first_rank if first_rank is not None else 0.0
            )

            if hit:
                total_hits += 1

            reciprocal_rank_sum += reciprocal_rank

            category = item["category"]
            stats = category_stats[category]

            stats["total"] += 1
            stats["hits"] += int(hit)
            stats["reciprocal_rank_sum"] += reciprocal_rank

            retrieved_sources = [
                {
                    "document_id": result["document_id"],
                    "document_title": result["document_title"],
                    "reference_type": result["node_type"],
                    "reference_number": result["section_number"],
                    "title": result["title"],
                    "priority_match": result["priority_match"],
                }
                for result in retrieved
            ]

            results.append({
                "id": item["id"],
                "category": category,
                "question": item["question"],
                "expected_sources": expected_sources,
                "retrieved_sources": retrieved_sources,
                "hit_at_5": hit,
                "first_match_rank": first_rank,
                "reciprocal_rank": reciprocal_rank,
            })

            status = "PASS" if hit else "MISS"

            print(
                f"[{index:02}/{len(questions)}] "
                f"{status} | {category} | "
                f"Rank: {first_rank or '-'}"
            )

    finally:
        db.close()

    total_questions = len(questions)

    hit_rate = total_hits / total_questions if total_questions else 0
    mrr = (
        reciprocal_rank_sum / total_questions
        if total_questions else 0
    )
    source_recall = (
        matched_expected_sources / total_expected_sources
        if total_expected_sources else 0
    )

    report = {
        "total_questions": total_questions,
        "top_k": TOP_K,
        "candidate_limit": CANDIDATE_LIMIT,
        "overall_metrics": {
            "hit_at_5": round(hit_rate, 4),
            "mrr": round(mrr, 4),
            "expected_source_recall": round(source_recall, 4),
            "hits": total_hits,
            "misses": total_questions - total_hits,
        },
        "category_metrics": {},
        "results": results,
    }

    for category, stats in sorted(category_stats.items()):
        report["category_metrics"][category] = {
            "total": stats["total"],
            "hits": stats["hits"],
            "misses": stats["total"] - stats["hits"],
            "hit_at_5": round(
                stats["hits"] / stats["total"], 4
            ),
            "mrr": round(
                stats["reciprocal_rank_sum"] / stats["total"], 4
            ),
        }

    with open(RESULTS_FILE, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=2, ensure_ascii=False)

    print("\n========== EVALUATION SUMMARY ==========")
    print(f"Total questions: {total_questions}")
    print(f"Hit@5: {hit_rate:.2%}")
    print(f"MRR: {mrr:.4f}")
    print(f"Expected source recall: {source_recall:.2%}")
    print(f"Hits: {total_hits}")
    print(f"Misses: {total_questions - total_hits}")

    print("\n========== CATEGORY METRICS ==========")

    for category, stats in report["category_metrics"].items():
        print(
            f"{category}: "
            f"Hit@5={stats['hit_at_5']:.2%}, "
            f"MRR={stats['mrr']:.4f}, "
            f"Hits={stats['hits']}/{stats['total']}"
        )

    print(f"\nDetailed results saved to: {RESULTS_FILE}")


if __name__ == "__main__":
    evaluate()
