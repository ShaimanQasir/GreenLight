"""Centralized configuration and YAML loader for all Greenlight services."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class BaseServiceSettings(BaseSettings):
    """Environment-backed settings shared across microservices."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"
    debug: bool = False
    service_name: str = "greenlight-service"

    # Security
    jwt_secret_key: str = "change-me-in-local-env-32-bytes-minimum"
    jwt_algorithm: str = "HS256"
    jwt_access_expire_minutes: int = 15
    jwt_refresh_expire_days: int = 7
    jwt_expire_minutes: int = 15
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173"
    google_client_id: str = ""
    google_tokeninfo_url: str = "https://oauth2.googleapis.com/tokeninfo"
    google_userinfo_url: str = "https://www.googleapis.com/oauth2/v3/userinfo"

    @property
    def cors_origin_list(self) -> list[str]:
        """Return configured non-empty CORS origins cleanly split for FastAPI."""
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return origins or ["http://localhost:3000"]

    # Datastores (Postgres + pgvector & Redis)
    database_url: str = "postgresql+asyncpg://greenlight:greenlight_dev@localhost:5432/greenlight"
    redis_url: str = "redis://localhost:6379/0"

    # Internal microservice URLs (Kubernetes / Compose DNS)
    m2_profile_url: str = "http://profile:8000"
    m3_orchestrator_url: str = "http://orchestrator:8000"
    m4_scouts_url: str = "http://scouts:8000"
    m5_tools_url: str = "http://tools:8000"
    m6_rag_url: str = "http://rag:8000"
    m7_analyst_url: str = "http://analyst:8000"
    m8_ideation_url: str = "http://ideation:8000"
    m9_validators_url: str = "http://validators:8000"
    m10_scorer_url: str = "http://scorer:8000"
    m11_verdict_url: str = "http://verdict:8000"
    m12_critic_url: str = "http://critic:8000"
    m13_agentops_url: str = "http://agentops:8000"

    # Hosted LLM Chain: 1st Gemini -> 2nd Groq/Grok OpenAI-compatible
    local_gguf_model_path: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    grok_api_key: str = ""
    grok_base_url: str = "https://api.groq.com/openai/v1"
    grok_model: str = "openai/gpt-oss-20b"
    llm_mock_mode: bool = False
    llm_via_m5_proxy: bool = False

    # RAG / Embeddings (M6 / M6i)
    embedding_provider: str = "local"  # "local" | "gemini"
    embedding_model: str = "bge-small-compat-384"
    gemini_embedding_model: str = "text-embedding-004"

    # Official Scout API Credentials
    github_token: str = ""
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "GreenlightStudentValidator/1.0"
    producthunt_token: str = ""

    # Config / Rubric directories (mounted via K8s ConfigMap or repo)
    config_dir: str = str(PROJECT_ROOT / "config")
    rubrics_dir: str = str(PROJECT_ROOT / "rubrics")
    traces_dir: str = str(PROJECT_ROOT / "traces")


@lru_cache(maxsize=8)
def get_settings() -> BaseServiceSettings:
    """Return cached service settings instance."""
    return BaseServiceSettings()


@lru_cache(maxsize=32)
def load_yaml_file(path: str) -> dict[str, Any]:
    """Load and parse a YAML file into a dictionary."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"YAML config file not found: {file_path}")
    with file_path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return data if isinstance(data, dict) else {}
