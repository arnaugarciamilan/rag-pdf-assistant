"""Modelos Pydantic v2: contratos de la API y esquema de salida estructurada del LLM."""

from datetime import datetime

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
class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    doc_ids: list[str] | None = Field(
        default=None, description="Si se indica, la búsqueda se limita a estos documentos."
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
    answer: str = Field(description="Respuesta en Markdown basada solo en los fragmentos.")
    citations: list[LLMCitation] = Field(
        description="Fragmentos que respaldan la respuesta. Lista vacía si no hay información."
    )


class HealthResponse(BaseModel):
    status: str
    chat_model: str
    embedding_model: str
    indexed_chunks: int
