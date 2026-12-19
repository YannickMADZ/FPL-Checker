"""Configuration lue depuis les variables d'environnement (fichier .env)."""
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(BACKEND_DIR.parent / ".env", ".env"),
                                      env_file_encoding="utf-8", extra="ignore")

    app_env: str = "dev"
    # Base applicative : SQLite en dev, PostgreSQL en prod
    database_url: str = f"sqlite:///{BACKEND_DIR / 'fpl.db'}"
    # Référentiels OACI (fichier DuckDB produit par `python -m app.reference.ingest`)
    reference_db: Path = BACKEND_DIR / "reference.duckdb"
    data_dir: Path = BACKEND_DIR / "data"
    cors_origins: str = "http://localhost:5173,http://localhost:8080"

    # RAG
    rag_enabled: bool = False
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""                     # Qdrant Cloud / serveur protégé
    qdrant_host: str = ""                        # Render : nom interne du service privé Qdrant
    qdrant_port: int = 6333
    rag_auto_ingest: bool = False                # indexer au démarrage si l'index n'existe pas
    qdrant_collection: str = "aviation_docs"     # alias interrogé par l'API
    embedding_model: str = "BAAI/bge-m3"
    reranker_model: str = "BAAI/bge-reranker-v2-m3"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"

    @field_validator("qdrant_url", "qdrant_api_key", "anthropic_api_key", "qdrant_host", mode="before")
    @classmethod
    def _strip(cls, v):
        """Espaces de copier-coller retirés aux extrémités ; un espace INTERNE reste une erreur visible."""
        return v.strip() if isinstance(v, str) else v

    @field_validator("database_url")
    @classmethod
    def _sqlalchemy_url(cls, v: str) -> str:
        """Render, Heroku… fournissent postgres:// ou postgresql:// : on impose le pilote psycopg 3."""
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
