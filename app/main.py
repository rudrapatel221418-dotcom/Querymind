"""
FastAPI application entry point for QueryMind (Phase 12).

Purpose:
    Configures CORS, Request-ID tracking middleware, structured exception
    handlers, Swagger UI documentation, `/health`, and all API routers.
"""

import logging
import os
import time
import uuid

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.auth_routes import router as auth_router
from app.api.conversation_routes import router as conversation_router
from app.api.query_routes import router as query_router
from app.api.schema_routes import router as schema_router
from app.api.schemas import HealthResponse
from app.config import settings
from app.database.db_connection import test_biz_connection
from app.utils.exceptions import LLMRateLimitError, LLMServiceError


logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("querymind")


app = FastAPI(
    title="QueryMind API",
    description=(
        "Intelligent Database Copilot with Self-Correcting AI Agents. "
        "Converts natural language into validated, read-only MySQL queries."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Secure CORS configuration (configurable via CORS_ORIGINS env var)
_raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:8501,http://127.0.0.1:8501")
ALLOWED_ORIGINS = [origin.strip() for origin in _raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def add_request_id_and_logging(request: Request, call_next):
    """Attach a unique X-Request-ID header and log request timing."""
    request_id = str(uuid.uuid4())[:12]
    request.state.request_id = request_id
    start = time.perf_counter()

    response = await call_next(request)

    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request_id=%s method=%s path=%s status=%s duration_ms=%s",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response


# --- Structured Exception Handlers (Never leak credentials or stack traces) ---

@app.exception_handler(LLMRateLimitError)
async def rate_limit_handler(request: Request, exc: LLMRateLimitError):
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={
            "detail": str(exc),
            "request_id": getattr(request.state, "request_id", None),
        },
    )


@app.exception_handler(LLMServiceError)
async def llm_error_handler(request: Request, exc: LLMServiceError):
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={
            "detail": str(exc),
            "request_id": getattr(request.state, "request_id", None),
        },
    )


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "detail": str(exc),
            "request_id": getattr(request.state, "request_id", None),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    req_id = getattr(request.state, "request_id", None)
    logger.error("request_id=%s unhandled_error=%s", req_id, type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An internal server error occurred.",
            "request_id": req_id,
        },
    )


# --- Health & Routers ---

@app.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check() -> HealthResponse:
    """Check API, Gemini LLM configuration, and read-only MySQL connectivity."""
    db_status = test_biz_connection()
    return HealthResponse(
        status="healthy" if db_status["connected"] else "degraded",
        app_name=settings.APP_NAME,
        environment=settings.APP_ENV,
        gemini_configured=settings.is_gemini_configured(),
        groq_configured=settings.is_groq_configured(),
        business_db_connected=db_status["connected"],
    )


app.include_router(auth_router)
app.include_router(schema_router)
app.include_router(query_router)
app.include_router(conversation_router)
