
from fastapi import APIRouter

from app.config import APP_NAME, APP_VERSION

router = APIRouter(tags=["System"])


@router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": APP_NAME,
        "version": APP_VERSION
    }
