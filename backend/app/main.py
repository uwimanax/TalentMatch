
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import (
    Base,
    SessionLocal,
    engine,
    ensure_job_qualifications_column,
    ensure_user_email_verification_columns,
)
from .routers import auth, chat, courses, employer, jobs, seeker
from .services.embeddings import embedder
from .services.vector_store import course_store
from .services.course_advisor import ensure_course_index


# --------------------------------------------------
# LOGGING CONFIGURATION
# --------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# APPLICATION LIFESPAN
# --------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info("Starting TalentMatch AI backend...")

    # Database initialization
    try:
        logger.info("Initializing database tables...")

        Base.metadata.create_all(bind=engine)

        logger.info("Database tables initialized successfully.")

        logger.info("Checking user email verification columns...")

        ensure_user_email_verification_columns()

        logger.info("User verification columns checked.")

        logger.info("Checking job qualification columns...")

        ensure_job_qualifications_column()

        logger.info("Job qualification columns checked.")

    except Exception:
        logger.exception("Database initialization failed.")
        raise

    logger.info("TalentMatch AI backend is ready.")

    # Continue server startup without blocking on AI indexing.
    yield

    logger.info("Shutting down TalentMatch AI backend...")


# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title=settings.app_name,
    description=(
        "AI-powered recruitment matching with CV analysis, "
        "hybrid job matching and retrieval-augmented course advice."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# API ROUTERS
# --------------------------------------------------

app.include_router(auth.router)
app.include_router(jobs.router)
app.include_router(seeker.router)
app.include_router(employer.router)
app.include_router(courses.router)
app.include_router(chat.router)


# --------------------------------------------------
# HOME ENDPOINT
# --------------------------------------------------

@app.get("/", tags=["System"])
def root():
    return {
        "name": settings.app_name,
        "status": "ok",
        "message": "TalentMatch AI backend is running.",
        "docs": "/docs",
    }


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/health", tags=["System"])
def health():

    return {
        "status": "ok",
        "environment": settings.environment,
        "ai_configured": bool(settings.anthropic_api_key.strip()),
        "embedding_model": settings.embedding_model,
        "embedding_backend": embedder.backend,
        "vector_store": course_store.backend,
    }


# --------------------------------------------------
# COURSE INDEX INITIALIZATION
# --------------------------------------------------

@app.post("/admin/initialize-course-index", tags=["Admin"])
def initialize_course_index():

    db = SessionLocal()

    try:
        logger.info("Starting course index initialization...")

        ensure_course_index(db)

        logger.info("Course index initialized successfully.")

        return {
            "status": "success",
            "message": "Course index initialized successfully.",
        }

    except Exception:
        logger.exception("Course index initialization failed.")

        return {
            "status": "error",
            "message": "Course index initialization failed. Check backend logs.",
        }

    finally:
        db.close()
