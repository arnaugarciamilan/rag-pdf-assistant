"""Configuración de la aplicación cargada desde variables de entorno / .env."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", populate_by_name=True
    )

    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")

    embedding_model: str = Field(default="gemini-embedding-001", alias="EMBEDDING_MODEL")
    embedding_dimensions: int = Field(default=768, alias="EMBEDDING_DIMENSIONS")
    chat_model: str = Field(default="gemini-3.8-flash", alias="CHAT_MODEL")
    # Se usa si el principal agota su cuota o está saturado. Vacío = sin modelo de reserva.
    chat_fallback_model: str = Field(default="gemini-3.5-flash-lite", alias="CHAT_FALLBACK_MODEL")

    chroma_path: str = Field(default="./chroma_db", alias="CHROMA_PATH")
    collection_name: str = Field(default="pdf_chunks", alias="COLLECTION_NAME")
    storage_path: str = Field(default="./storage/pdfs", alias="STORAGE_PATH")

    chunk_size: int = Field(default=800, alias="CHUNK_SIZE")
    chunk_overlap: int = Field(default=150, alias="CHUNK_OVERLAP")
    top_k: int = Field(default=5, alias="TOP_K")

    # Conversación y razonamiento
    history_turns: int = Field(default=10, alias="HISTORY_TURNS")
    temperature: float = Field(default=0.4, alias="TEMPERATURE")
    # minimal | low | medium | high (modelos Gemini 3.x). Vacío = valor por defecto del modelo.
    thinking_level: str = Field(default="medium", alias="THINKING_LEVEL")

    # Modo estudio: texto máximo enviado al modelo y fragmentos usados si se indica un tema
    study_max_chars: int = Field(default=120_000, alias="STUDY_MAX_CHARS")
    study_topic_chunks: int = Field(default=20, alias="STUDY_TOPIC_CHUNKS")
    max_upload_mb: int = Field(default=25, alias="MAX_UPLOAD_MB")

    # Demo pública: aísla a cada visitante (cabecera X-Session-Id) y aplica límites de uso.
    demo_mode: bool = Field(default=False, alias="DEMO_MODE")
    max_docs_per_session: int = Field(default=3, alias="MAX_DOCS_PER_SESSION")
    max_pages_per_doc: int = Field(default=0, alias="MAX_PAGES_PER_DOC")  # 0 = sin límite
    rate_limit_per_minute: int = Field(default=0, alias="RATE_LIMIT_PER_MINUTE")  # 0 = sin límite
    daily_request_cap: int = Field(default=0, alias="DAILY_REQUEST_CAP")  # 0 = sin límite

    # Carpeta con el frontend compilado (dist/). Si existe, FastAPI lo sirve en "/".
    static_dir: str = Field(default="", alias="STATIC_DIR")

    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173", alias="CORS_ORIGINS"
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
