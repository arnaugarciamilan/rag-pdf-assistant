"""Modo estudio: flashcards, test, resumen y glosario generados a partir de los PDFs.

Igual que en el chat, el modelo solo indica de qué fragmento sale cada elemento; el
archivo, la página y el fragmento citado se obtienen de los metadatos y se verifican aquí.
"""

from __future__ import annotations

import logging
import random

from config import Settings
from errors import LLMServiceError
from llm_client import LLMClient
from prompts import (
    DIFFICULTY_HINTS,
    FLASHCARDS_PROMPT,
    GLOSSARY_PROMPT,
    QUIZ_PROMPT,
    SUMMARY_PROMPT,
)
from rag_service import RAGService, RetrievedChunk, build_context
from schemas import (
    Flashcard,
    FlashcardsResponse,
    GlossaryResponse,
    GlossaryTerm,
    LLMFlashcards,
    LLMGlossary,
    LLMQuiz,
    LLMSummary,
    QuizQuestion,
    QuizResponse,
    Source,
    StudyRequest,
    SummaryResponse,
    SummarySection,
)
from text_utils import normalize_whitespace, strip_ref_markers

logger = logging.getLogger(__name__)

STUDY_TEMPERATURE = 0.5
QUIZ_OPTIONS = 4


def _key(text: str) -> str:
    """Clave para detectar duplicados (sin mayúsculas, espacios ni puntuación final)."""
    return normalize_whitespace(text).lower().rstrip(" .?¿!¡:")


class StudyService:
    def __init__(self, settings: Settings, llm: LLMClient, rag: RAGService) -> None:
        self.settings = settings
        self.llm = llm
        self.rag = rag
        self._rng = random.Random()

    # ------------------------------------------------------------------ helpers
    def _material(
        self, req: StudyRequest, session: str | None
    ) -> tuple[list[RetrievedChunk], dict[int, RetrievedChunk]]:
        chunks = self.rag.collect_chunks(
            req.doc_ids, req.topic, self.settings.study_max_chars, session
        )
        return chunks, {c.ref: c for c in chunks}

    @staticmethod
    def _prompt(req: StudyRequest, chunks: list[RetrievedChunk], task: str) -> str:
        parts = [f"FRAGMENTOS:\n{build_context(chunks)}", f"TAREA:\n{task}"]
        if req.topic and req.topic.strip():
            parts.append(f"Céntrate en este tema: {req.topic.strip()}")
        return "\n\n".join(parts)

    @staticmethod
    def _source(by_ref: dict[int, RetrievedChunk], ref: int, quote: str | None) -> Source | None:
        chunk = by_ref.get(ref)
        if chunk is None:
            logger.warning("Elemento de estudio con fragmento inexistente: %s", ref)
            return None
        return chunk.to_source(quote)

    # ------------------------------------------------------------------ flashcards
    def flashcards(self, req: StudyRequest, session: str | None = None) -> FlashcardsResponse:
        chunks, by_ref = self._material(req, session)
        task = f"Genera {req.count} flashcards. {DIFFICULTY_HINTS[req.difficulty]}"
        out = self.llm.generate(
            self._prompt(req, chunks, task),
            FLASHCARDS_PROMPT,
            LLMFlashcards,
            "flashcards",
            temperature=STUDY_TEMPERATURE,
        )

        cards: list[Flashcard] = []
        seen: set[str] = set()
        for c in out.cards:
            front, back = strip_ref_markers(c.front), strip_ref_markers(c.back)
            if not front or not back or _key(front) in seen:
                continue
            seen.add(_key(front))
            cards.append(
                Flashcard(front=front, back=back, source=self._source(by_ref, c.chunk_ref, c.quote))
            )
        if not cards:
            raise LLMServiceError("El modelo no generó flashcards válidas. Inténtalo de nuevo.")
        return FlashcardsResponse(cards=cards[: req.count])

    # ------------------------------------------------------------------ test
    def quiz(self, req: StudyRequest, session: str | None = None) -> QuizResponse:
        chunks, by_ref = self._material(req, session)
        task = (
            f"Genera {req.count} preguntas de opción múltiple. {DIFFICULTY_HINTS[req.difficulty]}"
        )
        out = self.llm.generate(
            self._prompt(req, chunks, task),
            QUIZ_PROMPT,
            LLMQuiz,
            "test",
            temperature=STUDY_TEMPERATURE,
        )

        questions: list[QuizQuestion] = []
        seen: set[str] = set()
        for q in out.questions:
            options = [normalize_whitespace(o) for o in q.options if o and o.strip()]
            valid = (
                len(options) == QUIZ_OPTIONS
                and len({_key(o) for o in options}) == QUIZ_OPTIONS
                and 0 <= q.correct_index < QUIZ_OPTIONS
                and q.question.strip()
                and _key(q.question) not in seen
            )
            if not valid:
                logger.info("Pregunta descartada por formato inválido: %r", q.question[:80])
                continue
            seen.add(_key(q.question))
            # Los modelos tienden a poner la correcta siempre en la misma posición: se barajan.
            correct = options[q.correct_index]
            self._rng.shuffle(options)
            questions.append(
                QuizQuestion(
                    question=strip_ref_markers(q.question),
                    options=options,
                    correct_index=options.index(correct),
                    explanation=strip_ref_markers(q.explanation),
                    source=self._source(by_ref, q.chunk_ref, q.quote),
                )
            )
        if not questions:
            raise LLMServiceError("El modelo no generó preguntas válidas. Inténtalo de nuevo.")
        return QuizResponse(questions=questions[: req.count])

    # ------------------------------------------------------------------ resumen
    def summary(self, req: StudyRequest, session: str | None = None) -> SummaryResponse:
        chunks, by_ref = self._material(req, session)
        out = self.llm.generate(
            self._prompt(req, chunks, "Genera el resumen estructurado y el esquema."),
            SUMMARY_PROMPT,
            LLMSummary,
            "resumen",
            temperature=0.3,
        )

        sections: list[SummarySection] = []
        for s in out.sections:
            points = [strip_ref_markers(p) for p in s.points if p.strip()]
            if not s.heading.strip() or not points:
                continue
            sources: list[Source] = []
            seen_refs: set[int] = set()
            for ref in s.chunk_refs:
                if ref in seen_refs:
                    continue
                seen_refs.add(ref)
                src = self._source(by_ref, ref, None)
                if src:
                    sources.append(src)
            sections.append(
                SummarySection(heading=s.heading.strip(), points=points, sources=sources[:4])
            )

        concepts: list[str] = []
        for concept in out.key_concepts:
            if concept.strip() and _key(concept) not in {_key(c) for c in concepts}:
                concepts.append(concept.strip())

        if not sections:
            raise LLMServiceError("El modelo no generó un resumen válido. Inténtalo de nuevo.")
        return SummaryResponse(
            title=out.title.strip() or "Resumen",
            overview=strip_ref_markers(out.overview),
            sections=sections,
            key_concepts=concepts,
        )

    # ------------------------------------------------------------------ glosario
    def glossary(self, req: StudyRequest, session: str | None = None) -> GlossaryResponse:
        chunks, by_ref = self._material(req, session)
        task = f"Genera un glosario con hasta {req.count} términos."
        out = self.llm.generate(
            self._prompt(req, chunks, task),
            GLOSSARY_PROMPT,
            LLMGlossary,
            "glosario",
            temperature=0.2,
        )

        terms: dict[str, GlossaryTerm] = {}
        for t in out.terms:
            term, definition = t.term.strip(), strip_ref_markers(t.definition)
            if not term or not definition or _key(term) in terms:
                continue
            terms[_key(term)] = GlossaryTerm(
                term=term, definition=definition, source=self._source(by_ref, t.chunk_ref, t.quote)
            )
        if not terms:
            raise LLMServiceError("El modelo no generó un glosario válido. Inténtalo de nuevo.")
        ordered = sorted(terms.values(), key=lambda g: g.term.casefold())
        return GlossaryResponse(terms=ordered[: req.count])
