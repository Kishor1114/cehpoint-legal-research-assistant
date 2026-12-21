
import logging

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.database.models import User

from app.database.connection import get_db
from app.database.models import ResearchThread, ResearchMessage
from app.services.research_service import ResearchService
from app.services.llm_service import LLMServiceError


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/research",
    tags=["Legal Research"],
)


class ResearchRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    limit: int = Field(default=5, ge=1, le=20)
    thread_id: int | None = Field(default=None, gt=0)


research_service = ResearchService()


@router.post("/ask")
def ask_legal_question(
    request: ResearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        thread = None

        # Validate the thread before performing research.
        if request.thread_id is not None:
            thread = (
                db.query(ResearchThread)
                .filter(
                    ResearchThread.id == request.thread_id,
                    ResearchThread.user_id == current_user.id,
                )
                .first()
            )

            if not thread:
                raise HTTPException(
                    status_code=404,
                    detail="Research thread not found.",
                )

        # Generate the legal research answer.
        result = research_service.answer_question(
            db=db,
            question=request.question,
            limit=request.limit,
        )

        # Automatically save the question and answer if a thread was supplied.
        if thread is not None:
            user_message = ResearchMessage(
                thread_id=thread.id,
                role="user",
                content=result["question"],
                citations=None,
            )

            assistant_message = ResearchMessage(
                thread_id=thread.id,
                role="assistant",
                content=result["answer"],
                citations=result.get("citations", []),
            )

            db.add(user_message)
            db.add(assistant_message)

            thread.updated_at = datetime.now(timezone.utc)

            db.commit()

        return result

    except HTTPException:
        db.rollback()
        raise

    except ValueError as exc:
        db.rollback()
        logger.exception("Research validation error")
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except LLMServiceError as exc:
        db.rollback()
        logger.exception("LLM service error")
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error in legal research endpoint")
        raise HTTPException(
            status_code=500,
            detail=f"Research processing failed: {type(exc).__name__}: {exc}",
        ) from exc
