"""API FastAPI de DocChat: chat RAG con citas exactas y modo estudio sobre PDFs."""

from __future__ import annotations

import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import (
    Depends,
    FastAPI,
    File,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from config import Settings, get_settings
from errors import (
    ConfigurationError,
    DocumentNotFoundError,
    LLMServiceError,
    RAGError,
    UsageLimitError,
)
from limits import RateLimiter
from llm_client import GeminiClient, LLMClient
from rag_service import RAGService
from schemas import (
    ChatRequest,
    ChatResponse,
    DeleteResponse,
    DemoLimits,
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

SESSION_RE = re.compile(r"^[A-Za-z0-9-]{16,64}$")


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
            "ChromaDB listo en %s (%d chunks) · modo demo: %s",
            settings.chroma_path,
            app.state.rag.count_chunks(),
            settings.demo_mode,
        )
        yield

    app = FastAPI(
        title="DocChat API",
        description="Chatea y estudia con tus PDFs con citas exactas "
        "(archivo, página y fragmento).",
        version="2.1.0",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.limiter = RateLimiter(settings.rate_limit_per_minute, settings.daily_request_cap)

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
    if settings.static_dir:
        mount_frontend(app, Path(settings.static_dir))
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


def get_session(
    request: Request,
    x_session_id: Annotated[str | None, Header()] = None,
    sid: Annotated[str | None, Query(include_in_schema=False)] = None,
) -> str | None:
    """En modo demo, cada navegador tiene su propio espacio (cabecera X-Session-Id;
    `?sid=` solo para enlaces directos al PDF). Fuera del modo demo no se aísla nada."""
    settings: Settings = request.app.state.settings
    if not settings.demo_mode:
        return None
    session = x_session_id or sid
    if not session or not SESSION_RE.fullmatch(session):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Falta un identificador de sesión válido.")
    return session


def rate_limited(request: Request, session: Annotated[str | None, Depends(get_session)]) -> None:
    """Cuenta una petición que llama al modelo (chat o estudio)."""
    limiter: RateLimiter = request.app.state.limiter
    key = session or (request.client.host if request.client else "anon")
    limiter.check(key)


RagDep = Annotated[RAGService, Depends(get_rag)]
StudyDep = Annotated[StudyService, Depends(get_study)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]
SessionDep = Annotated[str | None, Depends(get_session)]
RateLimited = Depends(rate_limited)


# -----------------------------------------------------------------------------
# Rutas (def síncronas: FastAPI las ejecuta en un threadpool porque PyMuPDF,
# ChromaDB y el SDK de Gemini son bloqueantes)
# -----------------------------------------------------------------------------
def register_routes(app: FastAPI) -> None:
    @app.get("/api/health", response_model=HealthResponse, tags=["sistema"])
    def health(rag: RagDep, settings: SettingsDep) -> HealthResponse:
        limits = (
            DemoLimits(
                max_docs=settings.max_docs_per_session,
                max_pages=settings.max_pages_per_doc,
                max_upload_mb=settings.max_upload_mb,
                requests_per_minute=settings.rate_limit_per_minute,
            )
            if settings.demo_mode
            else None
        )
        return HealthResponse(
            status="ok",
            chat_model=settings.chat_model,
            embedding_model=settings.embedding_model,
            indexed_chunks=rag.count_chunks(),
            demo_mode=settings.demo_mode,
            limits=limits,
        )

    # ---------------- Documentos ----------------
    @app.post("/api/upload", response_model=UploadResponse, tags=["documentos"])
    def upload(
        rag: RagDep,
        settings: SettingsDep,
        session: SessionDep,
        files: list[UploadFile] = File(...),
    ) -> UploadResponse:
        if not files:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "No se ha enviado ningún archivo.")

        max_bytes = settings.max_upload_mb * 1024 * 1024
        processed: list[DocumentInfo] = []
        errors: list[UploadError] = []
        existing = len(rag.list_documents(session)) if settings.demo_mode else 0

        for f in files:
            name = f.filename or "documento.pdf"
            try:
                limit = settings.max_docs_per_session
                if settings.demo_mode and existing + len(processed) >= limit:
                    raise UsageLimitError(
                        f"En esta demo puedes tener {limit} PDFs a la vez. "
                        "Elimina alguno para subir otro."
                    )
                if not name.lower().endswith(".pdf") and f.content_type != "application/pdf":
                    raise ValueError("Solo se admiten archivos PDF.")
                data = f.file.read(max_bytes + 1)
                if len(data) > max_bytes:
                    raise ValueError(f"Supera el máximo de {settings.max_upload_mb} MB.")
                if not data.startswith(b"%PDF"):
                    raise ValueError("El archivo no parece un PDF válido.")
                processed.append(rag.ingest_pdf(name, data, session))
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
    def list_documents(rag: RagDep, session: SessionDep) -> list[DocumentInfo]:
        return rag.list_documents(session)

    @app.get("/api/documents/{doc_id}/file", tags=["documentos"], response_class=FileResponse)
    def get_document_file(doc_id: str, rag: RagDep, session: SessionDep) -> FileResponse:
        path = rag.storage.get(doc_id)
        if path is None or (session and not rag.owns(doc_id, session)):
            raise DocumentNotFoundError(
                "El PDF original no está disponible (puede que se subiera antes de esta versión)."
            )
        return FileResponse(
            path,
            media_type="application/pdf",
            headers={"Cache-Control": "private, max-age=3600"},
        )

    @app.delete("/api/documents/{doc_id}", response_model=DeleteResponse, tags=["documentos"])
    def delete_document(doc_id: str, rag: RagDep, session: SessionDep) -> DeleteResponse:
        return DeleteResponse(doc_id=doc_id, deleted_chunks=rag.delete_document(doc_id, session))

    # ---------------- Chat ----------------
    @app.post("/api/chat", response_model=ChatResponse, tags=["chat"], dependencies=[RateLimited])
    def chat(req: ChatRequest, rag: RagDep, session: SessionDep) -> ChatResponse:
        question = req.question.strip()
        if not question:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "La pregunta está vacía.")
        doc_ids = [d for d in (req.doc_ids or []) if d] or None
        return rag.answer(question, doc_ids, req.history, session)

    # ---------------- Modo estudio ----------------
    @app.post(
        "/api/study/flashcards",
        response_model=FlashcardsResponse,
        tags=["estudio"],
        dependencies=[RateLimited],
    )
    def study_flashcards(
        req: StudyRequest, study: StudyDep, session: SessionDep
    ) -> FlashcardsResponse:
        return study.flashcards(req, session)

    @app.post(
        "/api/study/quiz", response_model=QuizResponse, tags=["estudio"], dependencies=[RateLimited]
    )
    def study_quiz(req: StudyRequest, study: StudyDep, session: SessionDep) -> QuizResponse:
        return study.quiz(req, session)

    @app.post(
        "/api/study/summary",
        response_model=SummaryResponse,
        tags=["estudio"],
        dependencies=[RateLimited],
    )
    def study_summary(req: StudyRequest, study: StudyDep, session: SessionDep) -> SummaryResponse:
        return study.summary(req, session)

    @app.post(
        "/api/study/glossary",
        response_model=GlossaryResponse,
        tags=["estudio"],
        dependencies=[RateLimited],
    )
    def study_glossary(req: StudyRequest, study: StudyDep, session: SessionDep) -> GlossaryResponse:
        return study.glossary(req, session)


# -----------------------------------------------------------------------------
# Frontend compilado (despliegue en un único servicio)
# -----------------------------------------------------------------------------
def mount_frontend(app: FastAPI, dist: Path) -> None:
    """Sirve el build de Vite desde la misma URL que la API (sin CORS)."""
    index = dist / "index.html"
    if not index.is_file():
        logger.warning("STATIC_DIR=%s no contiene index.html; no se sirve el frontend.", dist)
        return

    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    root = dist.resolve()

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Ruta de API no encontrada")
        candidate = (root / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
