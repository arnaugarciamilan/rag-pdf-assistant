"""Modelos Pydantic v2: contratos de la API y esquema de salida estructurada del LLM."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

NOT_FOUND_MESSAGE = "No encuentro información sobre esto en los documentos subidos."


# ---------- Documentos ----------
class DocumentInfo(BaseModel):
    doc_id: str
    filename: str
    num_pages: int
    num_chunks: int
    uploaded_at: datetime


class UploadError(BaseModel):
    filename: str
    error: str


class UploadResponse(BaseModel):
    documents: list[DocumentInfo]
    errors: list[UploadError] = Field(default_factory=list)


class DeleteResponse(BaseModel):
    doc_id: str
    deleted_chunks: int


# ---------- Chat ----------
class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., max_length=8000)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    doc_ids: list[str] | None = Field(
        default=None, description="Si se indica, la búsqueda se limita a estos documentos."
    )
    history: list[ChatTurn] = Field(
        default_factory=list,
        max_length=40,
        description="Turnos anteriores de la conversación (del más antiguo al más reciente).",
    )


class Source(BaseModel):
    filename: str
    page_number: int
    excerpt: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]


# ---------- Salida estructurada que debe devolver Gemini ----------
class LLMCitation(BaseModel):
    chunk_ref: int = Field(description="Número del fragmento citado, p. ej. 1 para [1].")
    quote: str = Field(
        description="Cita LITERAL copiada carácter a carácter del fragmento (máx. ~300 caracteres)."
    )


class LLMAnswer(BaseModel):
    answer: str = Field(description="Respuesta en Markdown, natural y en el idioma del usuario.")
    citations: list[LLMCitation] = Field(
        description="Fragmentos que respaldan los datos de la respuesta. Vacía si no se usan."
    )


class SearchPlan(BaseModel):
    """Paso previo: interpreta el último mensaje dentro de la conversación."""

    needs_documents: bool = Field(
        description="False si es charla (saludo, agradecimiento, pregunta sobre ti o sobre "
        "la conversación) y no hace falta buscar en los documentos."
    )
    search_query: str = Field(
        description="Pregunta autónoma para la búsqueda semántica, con las referencias del "
        "historial resueltas (p. ej. '¿y el plazo?' → 'plazo de preaviso del contrato')."
    )


class HealthResponse(BaseModel):
    status: str
    chat_model: str
    embedding_model: str
    indexed_chunks: int
