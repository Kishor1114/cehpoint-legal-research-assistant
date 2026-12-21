
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

router = APIRouter(
    prefix="/api/evaluation",
    tags=["Evaluation"],
)

RESULTS_FILE = (
    Path(__file__).resolve().parents[2]
    / "evaluation"
    / "results.json"
)


@router.get("/summary")
def get_evaluation_summary():
    if not RESULTS_FILE.exists():
        raise HTTPException(
            status_code=404,
            detail="Evaluation results not found. Run the evaluation first.",
        )

    try:
        with RESULTS_FILE.open("r", encoding="utf-8") as file:
            report = json.load(file)

        return {
            "total_questions": report.get("total_questions", 0),
            "top_k": report.get("top_k", 5),
            "overall_metrics": report.get("overall_metrics", {}),
            "category_metrics": report.get("category_metrics", {}),
            "answer_quality_metrics": {
                "citation_accuracy": None,
                "refusal_rate": None,
                "message": (
                    "Answer-level evaluation has not been run yet."
                ),
            },
        }

    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to read evaluation results.",
        ) from exc
