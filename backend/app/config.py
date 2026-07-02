"""Central application configuration.

All matching weights, Top-K sizes, and infrastructure endpoints are loaded from
environment variables (`.env`) so scoring logic is externally configurable
without a code redeploy (PRD v4.0 Non-Functional: Maintainability).
"""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- MongoDB Atlas ---
    mongodb_uri: str = Field(default="mongodb://localhost:27017")
    mongodb_db_name: str = Field(default="resume_matching")

    # --- Gemini ---
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-2.0-flash")

    # --- Embedding model (never Gemini) ---
    embedding_model: str = Field(default="sentence-transformers/all-MiniLM-L6-v2")

    # --- ChromaDB ---
    chroma_persist_dir: str = Field(default="./chroma_store")
    chroma_collection: str = Field(default="resume_chunks")

    # --- File storage ---
    file_storage_dir: str = Field(default="./file_storage")

    # --- Matching weights (must sum to 1.0) ---
    weight_skills: float = Field(default=0.35)
    weight_experience: float = Field(default=0.25)
    weight_technology: float = Field(default=0.20)
    weight_role: float = Field(default=0.15)
    weight_education: float = Field(default=0.05)

    # --- Top-K / ranking ---
    top_k_candidates: int = Field(default=20)
    top_n_results: int = Field(default=5)
    top_k_chunks_per_category: int = Field(default=1)
    max_chunk_chars: int = Field(default=600)

    # --- Upload / processing ---
    max_upload_mb: int = Field(default=10)
    parse_max_retries: int = Field(default=2)

    # --- CORS ---
    frontend_origin: str = Field(default="http://localhost:5173")

    @property
    def category_weights(self) -> dict[str, float]:
        return {
            "skills": self.weight_skills,
            "experience": self.weight_experience,
            "technology": self.weight_technology,
            "role": self.weight_role,
            "education": self.weight_education,
        }

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

# The 5 matching categories, in canonical order (PRD v4.0 Sec 14/18/19).
CATEGORIES: list[str] = ["skills", "experience", "role", "technology", "education"]
