"""API FastAPI de DocChat: chat RAG con citas exactas y modo estudio sobre PDFs."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from config import Settings, get_settings
from errors import ConfigurationError, DocumentNotFoundError, LLMServiceError, RAGError
from llm_client import GeminiClient, LLMClient
from rag_service import RAGService
from schemas import (
    ChatRequest,
    ChatResponse,
    DeleteResponse,
    DocumentInfo,
    FlashcardsResponse,
    GlossaryResponse,
    HealthResponse,
    QuizResponse,
    StudyRequest,
    SummaryResponse,
    UploadError,
    UploadResponse,
)
from storage import PDFStorage
from study_service import StudyService

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("docchat")


def build_services(
    settings: Settings, llm: LLMClient | None = None
) -> tuple[RAGService, StudyService]:
    """Construye los servicios. Los tests pasan un `llm` simulado."""
    client = llm or GeminiClient(settings)
    rag = RAGService(settings, client, PDFStorage(settings.storage_path))
    return rag, StudyService(settings, client, rag)


def create_app(settings: Settings | None = None, llm: LLMClient | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.rag, app.state.study = build_services(settings, llm)
        if not settings.gemini_api_key and llm is None:
            logger.warning("GEMINI_API_KEY no configurada: subir PDFs y chatear fallará.")
        logger.info(
            "ChromaDB listo en %s (%d chunks)", settings.chroma_path, app.state.rag.count_chunks()
        )
        yield

    app = FastAPI(
        title="DocChat API",
        description="Chatea y estudia con tus PDFs con citas exactas "
        "(archivo, página y fragmento).",
        version="2.0.0",
        lifespan=lifespan,
    )
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(RAGError)
    async def rag_error_handler(_: Request, exc: RAGError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})

    register_routes(app)
    return app


# -----------------------------------------------------------------------------
# Dependencias
# -----------------------------------------------------------------------------
def get_rag(request: Request) -> RAGService:
    rag: RAGService | None = getattr(request.app.state, "rag", None)
    if rag is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Servicio no inicializado")
    return rag


def get_study(request: Request) -> StudyService:
    study: StudyService | None = getattr(request.app.state, "study", None)
    if study is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Servicio no inicializado")
    return study


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


RagDep = Annotated[RAGService, Depends(get_rag)]
StudyDep = Annotated[StudyService, Depends(get_study)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]


# -----------------------------------------------------------------------------
# Rutas (def síncronas: FastAPI las ejecuta en un threadpool porque PyMuPDF,
# ChromaDB y el SDK de Gemini son bloqueantes)
# -----------------------------------------------------------------------------
def register_routes(app: FastAPI) -> None:
    @app.get("/api/health", response_model=HealthResponse, tags=["sistema"])
    def health(rag: RagDep, settings: SettingsDep) -> HealthResponse:
        return HealthResponse(
            status="ok",
            chat_model=settings.chat_model,
            embedding_model=settings.embedding_model,
            indexed_chunks=rag.count_chunks(),
        )

    # ---------------- Documentos ----------------
    @app.post("/api/upload", response_model=UploadResponse, tags=["documentos"])
    def upload(
        rag: RagDep, settings: SettingsDep, files: list[UploadFile] = File(...)
    ) -> UploadResponse:
        if not files:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "No se ha enviado ningún archivo.")

        max_bytes = settings.max_upload_mb * 1024 * 1024
        processed: list[DocumentInfo] = []
        errors: list[UploadError] = []

        for f in files:
            name = f.filename or "documento.pdf"
            try:
                if not name.lower().endswith(".pdf") and f.content_type != "application/pdf":
                    raise ValueError("Solo se admiten archivos PDF.")
                data = f.file.read(max_bytes + 1)
                if len(data) > max_bytes:
                    raise ValueError(f"Supera el máximo de {settings.max_upload_mb} MB.")
                if not data.startswith(b"%PDF"):
                    raise ValueError("El archivo no parece un PDF válido.")
                processed.append(rag.ingest_pdf(name, data))
            except (ConfigurationError, LLMServiceError):
                # Errores globales (clave o API caída): no tiene sentido seguir con el resto.
                raise
            except (RAGError, ValueError) as exc:
                errors.append(UploadError(filename=name, error=str(exc)))
            finally:
                f.file.close()

        if not processed and errors:
            raise HTTPException(422, detail="; ".join(f"{e.filename}: {e.error}" for e in errors))
        return UploadResponse(documents=processed, errors=errors)

    @app.get("/api/documents", response_model=list[DocumentInfo], tags=["documentos"])
    def list_documents(rag: RagDep) -> list[DocumentInfo]:
        return rag.list_documents()

    @app.get("/api/documents/{doc_id}/file", tags=["documentos"], response_class=FileResponse)
    def get_document_file(doc_id: str, rag: RagDep) -> FileResponse:
        path = rag.storage.get(doc_id)
        if path is None:
            raise DocumentNotFoundError(
                "El PDF original no está disponible (puede que se subiera antes de esta versión)."
            )
        return FileResponse(
            path,
            media_type="application/pdf",
            headers={"Cache-Control": "private, max-age=3600"},
        )

    @app.delete("/api/documents/{doc_id}", response_model=DeleteResponse, tags=["documentos"])
    def delete_document(doc_id: str, rag: RagDep) -> DeleteResponse:
        return DeleteResponse(doc_id=doc_id, deleted_chunks=rag.delete_document(doc_id))

    # ---------------- Chat ----------------
    @app.post("/api/chat", response_model=ChatResponse, tags=["chat"])
    def chat(req: ChatRequest, rag: RagDep) -> ChatResponse:
        question = req.question.strip()
        if not question:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "La pregunta está vacía.")
        doc_ids = [d for d in (req.doc_ids or []) if d] or None
        return rag.answer(question, doc_ids, req.history)

    # ---------------- Modo estudio ----------------
    @app.post("/api/study/flashcards", response_model=FlashcardsResponse, tags=["estudio"])
    def study_flashcards(req: StudyRequest, study: StudyDep) -> FlashcardsResponse:
        return study.flashcards(req)

    @app.post("/api/study/quiz", response_model=QuizResponse, tags=["estudio"])
    def study_quiz(req: StudyRequest, study: StudyDep) -> QuizResponse:
        return study.quiz(req)

    @app.post("/api/study/summary", response_model=SummaryResponse, tags=["estudio"])
    def study_summary(req: StudyRequest, study: StudyDep) -> SummaryResponse:
        return study.summary(req)

    @app.post("/api/study/glossary", response_model=GlossaryResponse, tags=["estudio"])
    def study_glossary(req: StudyRequest, study: StudyDep) -> GlossaryResponse:
        return study.glossary(req)


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
