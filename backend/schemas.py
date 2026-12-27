"""Modelos Pydantic v2: contratos de la API y esquemas de salida estructurada del LLM."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

NOT_FOUND_MESSAGE = "No encuentro información sobre esto en los documentos subidos."


# =============================================================================
# Documentos
# =============================================================================
class DocumentInfo(BaseModel):
    doc_id: str
    filename: str
    num_pages: int
    num_chunks: int
    uploaded_at: datetime
    has_file: bool = Field(default=True, description="Si el PDF original está disponible.")


class UploadError(BaseModel):
    filename: str
    error: str


class UploadResponse(BaseModel):
    documents: list[DocumentInfo]
    errors: list[UploadError] = Field(default_factory=list)


class DeleteResponse(BaseModel):
    doc_id: str
    deleted_chunks: int


class Source(BaseModel):
    doc_id: str
    filename: str
    page_number: int
    excerpt: str


# =============================================================================
# Chat
# =============================================================================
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


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]


# =============================================================================
# Modo estudio — API
# =============================================================================
Difficulty = Literal["facil", "media", "dificil"]


class StudyRequest(BaseModel):
    doc_ids: list[str] | None = Field(default=None, description="Documentos a usar (None = todos).")
    topic: str | None = Field(
        default=None, max_length=200, description="Tema concreto en el que centrarse (opcional)."
    )
    count: int = Field(default=10, ge=1, le=40, description="Número de elementos a generar.")
    difficulty: Difficulty = "media"


class Flashcard(BaseModel):
    front: str
    back: str
    source: Source | None = None


class FlashcardsResponse(BaseModel):
    cards: list[Flashcard]


class QuizQuestion(BaseModel):
    question: str
    options: list[str]
    correct_index: int
    explanation: str
    source: Source | None = None


class QuizResponse(BaseModel):
    questions: list[QuizQuestion]


class SummarySection(BaseModel):
    heading: str
    points: list[str]
    sources: list[Source] = Field(default_factory=list)


class SummaryResponse(BaseModel):
    title: str
    overview: str
    sections: list[SummarySection]
    key_concepts: list[str]


class GlossaryTerm(BaseModel):
    term: str
    definition: str
    source: Source | None = None


class GlossaryResponse(BaseModel):
    terms: list[GlossaryTerm]


# =============================================================================
# Salida estructurada que debe devolver Gemini
# =============================================================================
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


class LLMFlashcard(BaseModel):
    front: str = Field(description="Pregunta o concepto, breve y concreto.")
    back: str = Field(description="Respuesta correcta y autocontenida (1-3 frases).")
    chunk_ref: int = Field(description="Fragmento del que sale la respuesta.")
    quote: str = Field(description="Cita literal del fragmento que respalda la respuesta.")


class LLMFlashcards(BaseModel):
    cards: list[LLMFlashcard]


class LLMQuizQuestion(BaseModel):
    question: str
    options: list[str] = Field(description="Exactamente 4 opciones, una sola correcta.")
    correct_index: int = Field(description="Índice (0-3) de la opción correcta.")
    explanation: str = Field(description="Por qué es correcta y por qué fallan las demás.")
    chunk_ref: int
    quote: str


class LLMQuiz(BaseModel):
    questions: list[LLMQuizQuestion]


class LLMSummarySection(BaseModel):
    heading: str
    points: list[str] = Field(description="Ideas clave de la sección, una frase cada una.")
    chunk_refs: list[int] = Field(description="Fragmentos en los que se basa la sección.")


class LLMSummary(BaseModel):
    title: str
    overview: str = Field(description="Resumen general en 3-6 frases (Markdown).")
    sections: list[LLMSummarySection]
    key_concepts: list[str] = Field(description="Conceptos clave (2-5 palabras cada uno).")


class LLMGlossaryTerm(BaseModel):
    term: str
    definition: str = Field(description="Definición según el documento (1-2 frases).")
    chunk_ref: int
    quote: str


class LLMGlossary(BaseModel):
    terms: list[LLMGlossaryTerm]


# =============================================================================
# Utilidades
# =============================================================================
class DemoLimits(BaseModel):
    max_docs: int
    max_pages: int
    max_upload_mb: int
    requests_per_minute: int


class HealthResponse(BaseModel):
    status: str
    chat_model: str
    embedding_model: str
    indexed_chunks: int
    demo_mode: bool = False
    limits: DemoLimits | None = None
