"""Reads .env once and exposes it as a simple Settings object."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Project root = the folder that contains main.py (one level above app/).
# Using this instead of the current folder means paths work from anywhere.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
EXPORTS_DIR = DATA_DIR / "exports"
CHROMA_DIR = DATA_DIR / "chroma"
CHECKPOINTS_DB_PATH = DATA_DIR / "checkpoints.db"
LLM_CACHE_DB_PATH = DATA_DIR / "llm_cache.db"
APP_DB_PATH = DATA_DIR / "app.db"

# Estimated price in US dollars per 1 million tokens: (input, output).
# These are ESTIMATES. Check them against Capgemini's price list before trusting the totals.
# A model that is not listed here shows its cost as "unknown".
MODEL_PRICES_PER_MILLION_TOKENS = {
    "claude-haiku-5-5": (1.00, 5.00),
    "claude-sonnet-5-5": (3.00, 15.00),
    # Gemini free tier on the dev Mac costs nothing.
    "gemini-2.5-flash": (0.0, 0.0),
    "gemini-2.5-flash-lite": (0.0, 0.0),
    "gemini-3.5-flash-lite": (0.0, 0.0),
    "gemini-3.1-flash-lite": (0.0, 0.0),
}

# Real environment variables win over .env (load_dotenv does not override).
load_dotenv(PROJECT_ROOT / ".env")


def read_text(name: str, default: str = "") -> str:
    """Return the variable, or the default when it is missing or empty."""
    # .env.example uses empty values, so empty must count as "not set".
    value = os.getenv(name, "").strip()
    if value == "":
        return default
    return value


def read_float(name: str, default: float) -> float:
    text = read_text(name)
    if text == "":
        return default
    return float(text)


def read_int(name: str, default: int) -> int:
    text = read_text(name)
    if text == "":
        return default
    return int(text)


def read_bool(name: str, default: bool) -> bool:
    text = read_text(name)
    if text == "":
        return default
    return text.lower() in ["true", "1", "yes"]


def read_csv_list(name: str, default: list[str]) -> list[str]:
    """Return a comma-separated env var as a cleaned list, or default when empty."""
    text = read_text(name)
    if text == "":
        return default
    return [item.strip().rstrip("/") for item in text.split(",") if item.strip() != ""]


@dataclass
class Settings:
    ai_key: str
    base_url: str
    ai_model: str
    ai_model_fast: str
    embedding_model: str
    embedding_base_url: str
    embedding_key: str
    database_url: str
    ai_max_concurrency: int
    embedding_batch_size: int
    enable_llm_cache: bool
    classifier_confidence_threshold: float
    min_match_score: float
    reuse_match_score: float
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"])
    cors_origin_regex: str | None = None

    @property
    def ai_configured(self) -> bool:
        """True when everything needed to call the chat model is set."""
        return self.ai_key != "" and self.base_url != "" and self.ai_model != ""

    @property
    def embeddings_configured(self) -> bool:
        """True when everything needed to call the embedding model is set."""
        return self.embedding_model == "local/minilm" or (
            self.embedding_key != ""
            and self.embedding_base_url != ""
            and self.embedding_model != ""
        )


def get_settings() -> Settings:
    ai_key = read_text("AI_KEY")
    base_url = read_text("BASE_URL")
    ai_model = read_text("AI_MODEL")

    return Settings(
        ai_key=ai_key,
        base_url=base_url,
        ai_model=ai_model,
        # Fallbacks: fast model -> smart model, embedding URL/key -> chat URL/key.
        ai_model_fast=read_text("AI_MODEL_FAST", ai_model),
        embedding_model=read_text("EMBEDDING_MODEL", "local/minilm"),
        embedding_base_url=read_text("EMBEDDING_BASE_URL", base_url),
        embedding_key=read_text("EMBEDDING_KEY", ai_key),
        database_url=read_text("DATABASE_URL", f"sqlite:///{APP_DB_PATH}"),
        cors_origins=read_csv_list("CORS_ORIGINS", ["http://localhost:3000", "http://127.0.0.1:3000"]),
        cors_origin_regex=read_text("CORS_ORIGIN_REGEX") or None,
        ai_max_concurrency=read_int("AI_MAX_CONCURRENCY", 3),
        embedding_batch_size=read_int("EMBEDDING_BATCH_SIZE", 20),
        enable_llm_cache=read_bool("ENABLE_LLM_CACHE", True),
        classifier_confidence_threshold=read_float("CLASSIFIER_CONFIDENCE_THRESHOLD", 0.7),
        min_match_score=read_float("MIN_MATCH_SCORE", 0.60),
        reuse_match_score=read_float("REUSE_MATCH_SCORE", 0.90),
    )
