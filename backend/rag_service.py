"""Servicio RAG: ingesta de PDFs, índice vectorial (ChromaDB) y chat con citas verificadas."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import chromadb
import pymupdf

from config import Settings
from errors import (
    DocumentNotFoundError,
    DocumentProcessingError,
    EmptyContextError,
    RAGError,
    UsageLimitError,
)
from llm_client import LLMClient
from prompts import PLANNER_PROMPT, SYSTEM_PROMPT
from schemas import (
    NOT_FOUND_MESSAGE,
    ChatResponse,
    ChatTurn,
    DocumentInfo,
    LLMAnswer,
    SearchPlan,
    Source,
)
from storage import PDFStorage
from text_utils import REF_RE, chunk_text, find_verbatim, strip_ref_markers, truncate_excerpt

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    ref: int
    text: str
    filename: str
    page_number: int
    doc_id: str
    chunk_index: int = 0
    distance: float = 0.0

    def to_source(self, quote: str | None = None) -> Source:
        """Crea una fuente cuyo fragmento SIEMPRE existe literalmente en el chunk:
        si la cita del modelo no aparece tal cual, se usa el texto real del chunk."""
        verbatim = find_verbatim(quote, self.text) if quote else None
        return Source(
            doc_id=self.doc_id,
            filename=self.filename,
            page_number=self.page_number,
            excerpt=truncate_excerpt(verbatim or self.text),
        )


def build_context(chunks: list[RetrievedChunk]) -> str:
    if not chunks:
        return "(no se ha recuperado ningún fragmento para este mensaje)"
    return "\n\n".join(
        f"[{c.ref}] (archivo: {c.filename}, página {c.page_number})\n{c.text}" for c in chunks
    )


def build_where(
    doc_ids: list[str] | None = None, session: str | None = None
) -> dict[str, Any] | None:
    """Filtro de Chroma por documentos y, en modo demo, por sesión del visitante."""
    clauses: list[dict[str, Any]] = []
    if doc_ids:
        clauses.append(
            {"doc_id": doc_ids[0]} if len(doc_ids) == 1 else {"doc_id": {"$in": doc_ids}}
        )
    if session:
        clauses.append({"session_id": session})
    if not clauses:
        return None
    return clauses[0] if len(clauses) == 1 else {"$and": clauses}


class RAGService:
    def __init__(self, settings: Settings, llm: LLMClient, storage: PDFStorage) -> None:
        self.settings = settings
        self.llm = llm
        self.storage = storage
        self._chroma = chromadb.PersistentClient(path=settings.chroma_path)
        self.collection = self._chroma.get_or_create_collection(
            name=settings.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    # ------------------------------------------------------------------ ingesta
    @staticmethod
    def extract_pages(pdf_bytes: bytes) -> list[tuple[int, str]]:
        """Devuelve [(número_de_página_1_based, texto)] conservando la página exacta."""
        try:
            with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
                if doc.needs_pass:
                    raise DocumentProcessingError("El PDF está protegido con contraseña.")
                return [(i + 1, page.get_text("text")) for i, page in enumerate(doc)]
        except DocumentProcessingError:
            raise
        except Exception as exc:  # PyMuPDF lanza tipos variados ante PDFs corruptos
            raise DocumentProcessingError(f"No se pudo leer el PDF: {exc}") from exc

    def ingest_pdf(
        self, filename: str, pdf_bytes: bytes, session: str | None = None
    ) -> DocumentInfo:
        pages = self.extract_pages(pdf_bytes)
        if not pages:
            raise DocumentProcessingError("El PDF no tiene páginas.")
        max_pages = self.settings.max_pages_per_doc
        if max_pages and len(pages) > max_pages:
            raise UsageLimitError(
                f"El PDF tiene {len(pages)} páginas y el máximo en esta demo es {max_pages}."
            )

        doc_id = uuid.uuid4().hex
        uploaded_at = datetime.now(UTC)
        ids: list[str] = []
        texts: list[str] = []
        metadatas: list[dict[str, str | int | float | bool]] = []

        chunk_index = 0
        for page_number, page_text in pages:
            for chunk in chunk_text(
                page_text, self.settings.chunk_size, self.settings.chunk_overlap
            ):
                ids.append(f"{doc_id}:{chunk_index}")
                texts.append(chunk)
                metadatas.append(
                    {
                        "doc_id": doc_id,
                        "filename": filename,
                        "page_number": page_number,
                        "chunk_index": chunk_index,
                        "num_pages": len(pages),
                        "uploaded_at": uploaded_at.isoformat(),
                        **({"session_id": session} if session else {}),
                    }
                )
                chunk_index += 1

        if not texts:
            raise DocumentProcessingError(
                "No se encontró texto extraíble (¿es un PDF escaneado sin OCR?)."
            )

        embeddings = self.llm.embed(texts, task_type="RETRIEVAL_DOCUMENT")
        self.storage.save(doc_id, pdf_bytes)
        try:
            self.collection.add(
                ids=ids,
                documents=texts,
                embeddings=embeddings,  # type: ignore[arg-type]
                metadatas=metadatas,  # type: ignore[arg-type]
            )
        except Exception as exc:
            self.storage.delete(doc_id)
            logger.exception("Error guardando en ChromaDB")
            raise RAGError(f"Error guardando en la base vectorial: {exc}") from exc

        logger.info("Indexado %s (%d páginas, %d chunks)", filename, len(pages), len(texts))
        return DocumentInfo(
            doc_id=doc_id,
            filename=filename,
            num_pages=len(pages),
            num_chunks=len(texts),
            uploaded_at=uploaded_at,
            has_file=True,
        )

    # ------------------------------------------------------------------ gestión
    def list_documents(self, session: str | None = None) -> list[DocumentInfo]:
        data = self.collection.get(
            where=build_where(session=session),  # type: ignore[arg-type]
            include=["metadatas"],
        )
        docs: dict[str, DocumentInfo] = {}
        for meta in data.get("metadatas") or []:
            if not meta:
                continue
            doc_id = str(meta["doc_id"])
            if doc_id in docs:
                docs[doc_id].num_chunks += 1
            else:
                docs[doc_id] = DocumentInfo(
                    doc_id=doc_id,
                    filename=str(meta["filename"]),
                    num_pages=int(meta.get("num_pages", 0) or 0),  # type: ignore[arg-type]
                    num_chunks=1,
                    uploaded_at=datetime.fromisoformat(str(meta["uploaded_at"])),
                    has_file=self.storage.get(doc_id) is not None,
                )
        return sorted(docs.values(), key=lambda d: d.uploaded_at, reverse=True)

    def owns(self, doc_id: str, session: str | None = None) -> bool:
        """True si el documento existe (y, en modo demo, pertenece a la sesión)."""
        found = self.collection.get(
            where=build_where([doc_id], session),  # type: ignore[arg-type]
            include=[],
            limit=1,
        )
        return bool(found.get("ids"))

    def delete_document(self, doc_id: str, session: str | None = None) -> int:
        where = build_where([doc_id], session)
        existing = self.collection.get(where=where, include=[])  # type: ignore[arg-type]
        count = len(existing.get("ids") or [])
        if count == 0:
            raise DocumentNotFoundError(f"No existe ningún documento con id '{doc_id}'.")
        self.collection.delete(where=where)  # type: ignore[arg-type]
        self.storage.delete(doc_id)
        logger.info("Eliminado doc %s (%d chunks)", doc_id, count)
        return count

    def count_chunks(self) -> int:
        return self.collection.count()

    # ------------------------------------------------------------------ recuperación
    def retrieve(
        self,
        query: str,
        doc_ids: list[str] | None,
        n_results: int | None = None,
        session: str | None = None,
    ) -> list[RetrievedChunk]:
        total = self.collection.count()
        if total == 0 or (session and not self.list_documents(session)):
            return []
        query_vec = self.llm.embed([query], task_type="RETRIEVAL_QUERY")[0]
        res = self.collection.query(
            query_embeddings=[query_vec],  # type: ignore[arg-type]
            n_results=min(n_results or self.settings.top_k, total),
            where=build_where(doc_ids, session),  # type: ignore[arg-type]
            include=["documents", "metadatas", "distances"],
        )
        docs = (res.get("documents") or [[]])[0]
        metas = (res.get("metadatas") or [[]])[0]
        dists = (res.get("distances") or [[]])[0]
        return [
            RetrievedChunk(
                ref=i + 1,
                text=text,
                filename=str(meta["filename"]),
                page_number=int(meta["page_number"]),  # type: ignore[arg-type]
                doc_id=str(meta["doc_id"]),
                chunk_index=int(meta.get("chunk_index", 0) or 0),  # type: ignore[arg-type]
                distance=float(dist),
            )
            for i, (text, meta, dist) in enumerate(zip(docs, metas, dists, strict=False))
        ]

    def collect_chunks(
        self,
        doc_ids: list[str] | None,
        topic: str | None,
        max_chars: int,
        session: str | None = None,
    ) -> list[RetrievedChunk]:
        """Selecciona el material para el modo estudio.

        - Con tema: los fragmentos más relevantes para ese tema, en orden de lectura.
        - Sin tema: todo el documento en orden; si supera `max_chars`, una muestra
          repartida uniformemente para cubrir todo el material.
        """
        if topic and topic.strip():
            chunks = self.retrieve(
                topic.strip(), doc_ids, self.settings.study_topic_chunks, session
            )
        else:
            data = self.collection.get(
                where=build_where(doc_ids, session),  # type: ignore[arg-type]
                include=["documents", "metadatas"],
            )
            chunks = [
                RetrievedChunk(
                    ref=0,
                    text=text,
                    filename=str(meta["filename"]),
                    page_number=int(meta["page_number"]),  # type: ignore[arg-type]
                    doc_id=str(meta["doc_id"]),
                    chunk_index=int(meta.get("chunk_index", 0) or 0),  # type: ignore[arg-type]
                )
                for text, meta in zip(
                    data.get("documents") or [], data.get("metadatas") or [], strict=False
                )
                if meta
            ]

        if not chunks:
            raise EmptyContextError(
                "No hay contenido indexado en los documentos seleccionados. "
                "Sube o selecciona un PDF."
            )

        chunks.sort(key=lambda c: (c.filename, c.doc_id, c.chunk_index))
        total = sum(len(c.text) for c in chunks)
        if total > max_chars:
            avg = total / len(chunks)
            keep = max(1, int(max_chars / avg))
            step = len(chunks) / keep
            logger.info("Material recortado a %d de %d fragmentos", keep, len(chunks))
            chunks = [chunks[int(i * step)] for i in range(keep)]

        for i, chunk in enumerate(chunks, start=1):
            chunk.ref = i
        return chunks

    # ------------------------------------------------------------------ chat
    @staticmethod
    def _format_history(history: list[ChatTurn]) -> str:
        lines = []
        for turn in history:
            who = "Usuario" if turn.role == "user" else "Asistente"
            lines.append(f"{who}: {truncate_excerpt(turn.content.strip(), 1500)}")
        return "\n".join(lines)

    def docs_overview(self, doc_ids: list[str] | None, session: str | None = None) -> str:
        docs = self.list_documents(session)
        if doc_ids:
            wanted = set(doc_ids)
            docs = [d for d in docs if d.doc_id in wanted]
        if not docs:
            return "(ninguno)"
        return "\n".join(f"- {d.filename} ({d.num_pages} páginas)" for d in docs)

    def _plan(self, question: str, history: list[ChatTurn]) -> SearchPlan:
        """Resuelve referencias al historial y detecta charla. Sin historial no hace falta."""
        if not history:
            return SearchPlan(needs_documents=True, search_query=question)
        prompt = f"HISTORIAL:\n{self._format_history(history[-6:])}\n\nÚLTIMO MENSAJE:\n{question}"
        try:
            plan = self.llm.generate(
                prompt, PLANNER_PROMPT, SearchPlan, "planificación", temperature=0.0, thinking=False
            )
        except RAGError:
            logger.warning("Falló la planificación; se busca con el mensaje original.")
            return SearchPlan(needs_documents=True, search_query=question)
        if not plan.search_query.strip():
            plan.search_query = question
        return plan

    def answer(
        self,
        question: str,
        doc_ids: list[str] | None = None,
        history: list[ChatTurn] | None = None,
        session: str | None = None,
    ) -> ChatResponse:
        history = (history or [])[-self.settings.history_turns :]
        plan = self._plan(question, history)
        logger.info("Plan: docs=%s query=%r", plan.needs_documents, plan.search_query)

        chunks = (
            self.retrieve(plan.search_query, doc_ids, session=session)
            if plan.needs_documents
            else []
        )

        parts = [f"DOCUMENTOS DISPONIBLES:\n{self.docs_overview(doc_ids, session)}"]
        if history:
            parts.append(f"HISTORIAL RECIENTE:\n{self._format_history(history)}")
        parts.append(f"FRAGMENTOS:\n{build_context(chunks)}")
        parts.append(f"MENSAJE DEL USUARIO:\n{question}")

        llm = self.llm.generate("\n\n".join(parts), SYSTEM_PROMPT, LLMAnswer, "generación")
        return self._postprocess(llm, chunks)

    @staticmethod
    def _postprocess(llm: LLMAnswer, chunks: list[RetrievedChunk]) -> ChatResponse:
        by_ref = {c.ref: c for c in chunks}
        answer = llm.answer.strip()
        if not answer:
            return ChatResponse(answer=NOT_FOUND_MESSAGE, sources=[])

        sources: list[Source] = []
        seen: set[tuple[str, int, str]] = set()

        def add(source: Source) -> None:
            key = (source.doc_id, source.page_number, source.excerpt)
            if key not in seen:
                seen.add(key)
                sources.append(source)

        for citation in llm.citations:
            chunk = by_ref.get(citation.chunk_ref)
            if chunk is None:
                logger.warning("Cita a fragmento inexistente: %s", citation.chunk_ref)
                continue
            add(chunk.to_source(citation.quote))

        # Respaldo: si el modelo no citó nada pero dejó marcadores [n] en la respuesta.
        if not sources:
            for ref in sorted({int(m) for m in REF_RE.findall(answer)}):
                if ref in by_ref:
                    add(by_ref[ref].to_source())

        return ChatResponse(answer=strip_ref_markers(answer), sources=sources)
