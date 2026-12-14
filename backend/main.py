"""API FastAPI del asistente RAG sobre PDFs."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import get_settings
from rag_service import (
    ConfigurationError,
    DocumentNotFoundError,
    DocumentProcessingError,
    LLMServiceError,
    RAGError,
    RAGService,
)
from schemas import (
    ChatRequest,
    ChatResponse,
    DeleteResponse,
    DocumentInfo,
    HealthResponse,
    UploadError,
    UploadResponse,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("rag-api")

settings = get_settings()
rag: RAGService | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global rag
    rag = RAGService(settings)
    if not settings.gemini_api_key:
        logger.warning("GEMINI_API_KEY no configurada: subir PDFs y chatear fallará.")
    logger.info("ChromaDB listo en %s (%d chunks)", settings.chroma_path, rag.count_chunks())
    yield


app = FastAPI(
    title="RAG PDF Assistant",
    description="Chatea con tus PDFs con citas exactas (archivo, página y fragmento).",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_rag() -> RAGService:
    if rag is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Servicio no inicializado")
    return rag


# ---------------------------------------------------------------------------
# Manejo centralizado de errores de dominio
# ---------------------------------------------------------------------------
@app.exception_handler(RAGError)
async def rag_error_handler(_: Request, exc: RAGError) -> JSONResponse:
    mapping: dict[type[RAGError], int] = {
        ConfigurationError: status.HTTP_500_INTERNAL_SERVER_ERROR,
        DocumentProcessingError: 422,
        DocumentNotFoundError: status.HTTP_404_NOT_FOUND,
        LLMServiceError: status.HTTP_502_BAD_GATEWAY,
    }
    code = next(
        (c for cls, c in mapping.items() if isinstance(exc, cls)),
        status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
    return JSONResponse(status_code=code, content={"detail": str(exc)})


# ---------------------------------------------------------------------------
# Rutas (def síncronas: FastAPI las ejecuta en un threadpool, ya que
# PyMuPDF, ChromaDB y el SDK de Gemini son bloqueantes)
# ---------------------------------------------------------------------------
@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    service = get_rag()
    return HealthResponse(
        status="ok",
        chat_model=settings.chat_model,
        embedding_model=settings.embedding_model,
        indexed_chunks=service.count_chunks(),
    )


@app.post("/api/upload", response_model=UploadResponse)
def upload(files: list[UploadFile] = File(...)) -> UploadResponse:
    service = get_rag()
    if not files:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No se ha enviado ningún archivo.")

    max_bytes = settings.max_upload_mb * 1024 * 1024
    processed: list[DocumentInfo] = []
    errors: list[UploadError] = []

    for f in files:
        name = f.filename or "documento.pdf"
        try:
            if not name.lower().endswith(".pdf") and f.content_type != "application/pdf":
                raise DocumentProcessingError("Solo se admiten archivos PDF.")
            data = f.file.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise DocumentProcessingError(f"Supera el máximo de {settings.max_upload_mb} MB.")
            if not data.startswith(b"%PDF"):
                raise DocumentProcessingError("El archivo no parece un PDF válido.")
            processed.append(service.ingest_pdf(name, data))
        except (ConfigurationError, LLMServiceError):
            # Errores globales (clave o API caída): no tiene sentido seguir con el resto.
            raise
        except RAGError as exc:
            errors.append(UploadError(filename=name, error=str(exc)))
        except Exception as exc:
            logger.exception("Error procesando %s", name)
            errors.append(UploadError(filename=name, error=f"Error inesperado: {exc}"))
        finally:
            f.file.close()

    if not processed and errors:
        raise HTTPException(
            422,
            detail="; ".join(f"{e.filename}: {e.error}" for e in errors),
        )
    return UploadResponse(documents=processed, errors=errors)


@app.get("/api/documents", response_model=list[DocumentInfo])
def list_documents() -> list[DocumentInfo]:
    return get_rag().list_documents()


@app.delete("/api/documents/{doc_id}", response_model=DeleteResponse)
def delete_document(doc_id: str) -> DeleteResponse:
    deleted = get_rag().delete_document(doc_id)
    return DeleteResponse(doc_id=doc_id, deleted_chunks=deleted)


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    question = req.question.strip()
    if not question:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La pregunta está vacía.")
    doc_ids = [d for d in (req.doc_ids or []) if d] or None
    return get_rag().answer(question, doc_ids, req.history)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
