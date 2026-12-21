
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database.connection import init_db
from app.api.health import router as health_router
from app.api.research import router as research_router
from app.api.threads import router as threads_router
from app.api.library import router as library_router
from app.api.evaluation import router as evaluation_router
from app.api.auth import router as auth_router

from app.config import APP_NAME, APP_VERSION, FRONTEND_URL


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database when the application starts
    init_db()

    yield

    # Add shutdown logic here if required


app = FastAPI(
    title=APP_NAME,
    description=(
        "A source-grounded legal research assistant "
        "for Indian IT and data protection legislation."
    ),
    version=APP_VERSION,
    lifespan=lifespan
)


# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        FRONTEND_URL,
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization"]
)


# Register API Routers
app.include_router(
    health_router,
    prefix="/api"
)

app.include_router(
    research_router
)

app.include_router(
    library_router
)

app.include_router(
    threads_router
)
app.include_router(
    evaluation_router
)
app.include_router(
    auth_router
)

# Root Endpoint
@app.get("/")
def root():
    return {
        "message": "Cehpoint Legal Research Assistant API",
        "docs": "/docs",
        "health": "/api/health",
        "research": "/api/research/ask"
    }
