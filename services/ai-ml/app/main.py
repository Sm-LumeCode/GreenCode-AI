"""
GreenCode AI – Member 1: AI/ML Intelligence Service
FastAPI application entry-point.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import detect, generate, rank, feedback, health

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
    allow_origins=["*"],   # Member 3 (VS Code extension) will call from localhost
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(detect.router)
app.include_router(generate.router)
app.include_router(rank.router)
app.include_router(feedback.router)


@app.get("/", include_in_schema=False)
async def root() -> dict:  # type: ignore[type-arg]
    return {
        "service": "GreenCode AI — ML Intelligence",
        "version": settings.service_version,
        "mode": settings.greencode_mode,
        "docs": "/docs",
    }
