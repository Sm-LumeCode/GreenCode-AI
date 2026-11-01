"""
GreenCode AI – Member 1: AI/ML Intelligence Service
FastAPI application entry-point.
"""
from __future__ import annotations

import re
from typing import Any
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.routers import detect, generate, rank, feedback, health
from app.schemas.models import ErrorResponse

MAX_REQUEST_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB payload limit


def _sanitize_secrets(message: str) -> str:
    """Mask any potential API keys, bearer tokens, or secrets."""
    if not message:
        return message
    # Mask gsk_... (Groq keys)
    message = re.sub(r"gsk_[a-zA-Z0-9_-]{20,}", "gsk_***[MASKED]***", message)
    # Mask bearer tokens
    message = re.sub(r"Bearer\s+[a-zA-Z0-9_\-\.]{15,}", "Bearer ***[MASKED]***", message)
    configured_key = settings.get_groq_api_key()
    if configured_key:
        message = message.replace(configured_key, "***[MASKED]***")
    return message


app = FastAPI(
    title="GreenCode AI — ML Intelligence Service",
    description=(
        "Member 1 service: opportunity detection, LLM candidate generation, "
        "candidate ranking, and opt-in feedback logging."
    ),
    version=settings.service_version,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # Member 3 (VS Code extension) calls from localhost
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def limit_request_size(request: Request, call_next: Any) -> Response:
    """Reject requests with Content-Length exceeding the limit."""
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > MAX_REQUEST_SIZE_BYTES:
                error = ErrorResponse(
                    error="PayloadTooLarge",
                    code="PAYLOAD_TOO_LARGE",
                    message=f"Request body exceeds maximum allowed limit of {MAX_REQUEST_SIZE_BYTES} bytes.",
                )
                return JSONResponse(status_code=413, content=error.model_dump())
        except ValueError:
            pass
    return await call_next(request)  # type: ignore[no-any-return]


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Format HTTPExceptions into structured ErrorResponse preserving detail."""
    clean_detail = _sanitize_secrets(str(exc.detail))
    error_resp = {
        "error": exc.__class__.__name__,
        "code": f"HTTP_{exc.status_code}",
        "message": clean_detail,
        "detail": clean_detail,
    }
    return JSONResponse(status_code=exc.status_code, content=error_resp)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Format validation errors into structured ErrorResponse."""
    error_resp = {
        "error": "ValidationError",
        "code": "INVALID_PAYLOAD",
        "message": "Request payload failed schema validation.",
        "detail": str(exc.errors()),
        "details": {"errors": exc.errors()},
    }
    return JSONResponse(status_code=422, content=error_resp)


app.include_router(health.router)
app.include_router(detect.router)
app.include_router(generate.router)
app.include_router(rank.router)
app.include_router(feedback.router)


@app.get("/", include_in_schema=False)
async def root() -> dict[str, Any]:
    return {
        "service": "GreenCode AI — ML Intelligence",
        "version": settings.service_version,
        "mode": settings.greencode_mode,
        "docs": "/docs",
    }
