"""
GreenCode AI – Member 1: AI/ML Intelligence Service
Configuration loaded from environment / .env file.
"""
from __future__ import annotations

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Runtime ───────────────────────────────────────────────
    greencode_mode: Literal["mock", "live"] = Field(
        default="mock", alias="GREENCODE_MODE"
    )
    service_version: str = Field(default="0.1.0", alias="SERVICE_VERSION")

    # ── Groq provider ─────────────────────────────────────────
    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    groq_model: str = Field(default="llama3-8b-8192", alias="GROQ_MODEL")
    groq_base_url: str = Field(
        default="https://api.groq.com/openai/v1", alias="GROQ_BASE_URL"
    )

    # ── Ollama provider ───────────────────────────────────────
    ollama_base_url: str = Field(
        default="http://localhost:11434", alias="OLLAMA_BASE_URL"
    )
    ollama_model: str = Field(default="codellama", alias="OLLAMA_MODEL")

    # ── Detector thresholds ───────────────────────────────────
    detector_complexity_threshold: int = Field(
        default=10, alias="DETECTOR_COMPLEXITY_THRESHOLD"
    )
    detector_loop_depth_threshold: int = Field(
        default=2, alias="DETECTOR_LOOP_DEPTH_THRESHOLD"
    )

    # ── Ranker weights ────────────────────────────────────────
    ranker_weight_runtime: float = Field(
        default=0.4, alias="RANKER_WEIGHT_RUNTIME"
    )
    ranker_weight_memory: float = Field(
        default=0.2, alias="RANKER_WEIGHT_MEMORY"
    )
    ranker_weight_energy: float = Field(
        default=0.3, alias="RANKER_WEIGHT_ENERGY"
    )
    ranker_weight_quality: float = Field(
        default=0.1, alias="RANKER_WEIGHT_QUALITY"
    )

    # ── Feedback logger ───────────────────────────────────────
    feedback_log_path: str = Field(
        default="./feedback.jsonl", alias="FEEDBACK_LOG_PATH"
    )

    # ── ML model artefact ─────────────────────────────────────
    ml_model_path: str = Field(
        default="./ml_models/detector.joblib", alias="ML_MODEL_PATH"
    )


# Singleton — import this everywhere
settings = Settings()
