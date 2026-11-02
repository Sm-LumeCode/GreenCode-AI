"""
GreenCode AI – Member 1: AI/ML Intelligence Service
Configuration loaded from environment / .env file.
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_SERVICE_DIR = Path(__file__).resolve().parent.parent
_ENV_FILE = _SERVICE_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # Resolve only the repository-owned file. A relative .env would make
        # behavior depend on whether Python was launched by VS Code, a shell,
        # or a service manager.
        env_file=_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Runtime ───────────────────────────────────────────────
    greencode_mode: Literal["mock", "live"] = Field(
        default="mock", alias="GREENCODE_MODE"
    )
    generation_fallback_enabled: bool = Field(default=False, alias="GREENCODE_GENERATION_FALLBACK_ENABLED")
    service_version: str = Field(default="0.1.0", alias="SERVICE_VERSION")

    # ── LLM Configuration ─────────────────────────────────────
    llm_provider: Literal["demo", "groq", "ollama", "chain"] = Field(
        default="groq", alias="LLM_PROVIDER"
    )
    provider_chain: str = Field(
        default="groq,ollama", alias="GREENCODE_PROVIDER_CHAIN"
    )

    # ── Groq provider ─────────────────────────────────────────
    groq_api_key: SecretStr = Field(default=SecretStr(""), alias="GROQ_API_KEY")
    groq_model: str = Field(default="openai/gpt-oss-20b", alias="GROQ_MODEL")
    groq_base_url: str = Field(
        default="https://api.groq.com/openai/v1", alias="GROQ_BASE_URL"
    )
    groq_tpm: int = Field(default=8000, alias="GROQ_TPM")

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
    feedback_enabled: bool = Field(default=False, alias="GREENCODE_FEEDBACK_ENABLED")

    # ── ML model artefact ─────────────────────────────────────
    ml_model_path: str = Field(
        default="./models/ml_detector_v1.joblib", alias="ML_MODEL_PATH"
    )

    def get_groq_api_key(self) -> str:
        """Return the Groq key for provider use, accepting safe runtime overrides."""
        value = self.groq_api_key
        if isinstance(value, SecretStr):
            return value.get_secret_value()
        # Pydantic validates constructor inputs; assignment overrides in tests and
        # integrations do not validate unless validate_assignment is enabled.
        if isinstance(value, str):
            return value
        return ""

    @model_validator(mode="after")
    def validate_ranker_weights(self) -> Self:
        weights = [
            self.ranker_weight_runtime,
            self.ranker_weight_memory,
            self.ranker_weight_energy,
            self.ranker_weight_quality,
        ]
        for w in weights:
            if w < 0:
                raise ValueError(f"Ranker weights must be non-negative, got {w}")
        total = sum(weights)
        if not (0.99 <= total <= 1.01):
            raise ValueError(
                f"Ranker weights must sum to approximately 1.0, got {total:.4f} "
                f"(runtime={self.ranker_weight_runtime}, memory={self.ranker_weight_memory}, "
                f"energy={self.ranker_weight_energy}, quality={self.ranker_weight_quality})"
            )
        return self


# Singleton — import this everywhere
settings = Settings()
