
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.services.research_service import ResearchService
from app.services.llm_service import LLMServiceError


router = APIRouter(
    prefix="/api/research",
    tags=["Legal Research"],
)


class ResearchRequest(BaseModel):
    question: str = Field(
        min_length=3,
        max_length=2000,
    )

    limit: int = Field(
        default=5,
        ge=1,
        le=20,
    )


research_service = ResearchService()


@router.post("/ask")
def ask_legal_question(
    request: ResearchRequest,
    db: Session = Depends(get_db),
):

    try:
        result = research_service.answer_question(
            db=db,
            question=request.question,
            limit=request.limit,
        )

        return result

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except LLMServiceError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while processing the question.",
        )
