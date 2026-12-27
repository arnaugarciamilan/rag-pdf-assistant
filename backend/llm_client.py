"""Cliente de Gemini: embeddings y generación con salida estructurada, reintentos y
gestión del nivel de razonamiento."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Protocol, TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from config import Settings
from errors import ConfigurationError, LLMServiceError, RAGError

logger = logging.getLogger(__name__)

T = TypeVar("T")
M = TypeVar("M", bound=BaseModel)

EMBED_BATCH_SIZE = 100  # Límite de textos por llamada de embed_content


class LLMClient(Protocol):
    """Interfaz que usan los servicios (permite inyectar un doble en los tests)."""

    def embed(self, texts: list[str], task_type: str) -> list[list[float]]: ...

    def generate(
        self,
        contents: str,
        system: str,
        schema: type[M],
        what: str,
        *,
        temperature: float | None = None,
        thinking: bool = True,
    ) -> M: ...


class GeminiClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: genai.Client | None = None
        self._thinking_supported = True
        self._temperature_supported = True

    @property
    def client(self) -> genai.Client:
        if self._client is None:
            if not self.settings.gemini_api_key:
                raise ConfigurationError(
                    "GEMINI_API_KEY no está configurada. "
                    "Copia .env.example a .env y añade tu clave."
                )
            self._client = genai.Client(api_key=self.settings.gemini_api_key)
        return self._client

    @staticmethod
    def _with_retry(fn: Callable[[], T], what: str, attempts: int = 4) -> T:
        """Reintenta con backoff exponencial ante 429/5xx (habitual en la capa gratuita)."""
        delay = 2.0
        for attempt in range(1, attempts + 1):
            try:
                return fn()
            except genai_errors.APIError as exc:
                code = getattr(exc, "code", None)
                retryable = code == 429 or (isinstance(code, int) and code >= 500)
                if not retryable or attempt == attempts:
                    logger.warning("Error de Gemini en %s: %s", what, exc)
                    raise LLMServiceError(f"Error de Gemini ({what}): {exc}") from exc
                logger.warning("Gemini %s en %s; reintento %d en %.0fs", code, what, attempt, delay)
                time.sleep(delay)
                delay *= 2
            except RAGError:
                raise
            except Exception as exc:  # red, timeouts…: se convierten en error de dominio
                logger.exception("Error inesperado en %s", what)
                raise LLMServiceError(f"Error inesperado ({what}): {exc}") from exc
        raise LLMServiceError(f"No se pudo completar {what}")  # pragma: no cover

    def embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), EMBED_BATCH_SIZE):
            batch = texts[i : i + EMBED_BATCH_SIZE]
            result = self._with_retry(
                lambda b=batch: self.client.models.embed_content(
                    model=self.settings.embedding_model,
                    contents=b,
                    config=types.EmbedContentConfig(
                        task_type=task_type,
                        output_dimensionality=self.settings.embedding_dimensions,
                    ),
                ),
                "embeddings",
            )
            if not result.embeddings or len(result.embeddings) != len(batch):
                raise LLMServiceError("Gemini devolvió un número inesperado de embeddings")
            vectors.extend([list(e.values or []) for e in result.embeddings])
        return vectors

    def generate(
        self,
        contents: str,
        system: str,
        schema: type[M],
        what: str,
        *,
        temperature: float | None = None,
        thinking: bool = True,
    ) -> M:
        """Genera una respuesta validada contra `schema`. Si el modelo no admite el nivel
        de razonamiento configurado, lo desactiva (y lo recuerda) y reintenta."""
        level = self.settings.thinking_level.strip().lower()
        use_thinking = thinking and bool(level) and self._thinking_supported
        temp = self.settings.temperature if temperature is None else temperature

        def call(with_thinking: bool) -> types.GenerateContentResponse:
            config = types.GenerateContentConfig(
                system_instruction=system,
                # Los modelos Gemini 3.x más recientes ignoran o rechazan `temperature`.
                temperature=temp if self._temperature_supported else None,
                response_mime_type="application/json",
                response_schema=schema,
                thinking_config=(
                    types.ThinkingConfig(thinking_level=level.upper()) if with_thinking else None
                ),
            )
            return self.client.models.generate_content(
                model=self.settings.chat_model, contents=contents, config=config
            )

        response: types.GenerateContentResponse | None = None
        for _ in range(3):  # como mucho: original, sin temperatura, sin razonamiento
            try:
                response = self._with_retry(lambda t=use_thinking: call(t), what)
                break
            except LLMServiceError as exc:
                message = str(exc).lower()
                if "temperature" in message and self._temperature_supported:
                    logger.warning("El modelo no admite `temperature`; se deja de enviar.")
                    self._temperature_supported = False
                elif use_thinking and "thinking" in message:
                    logger.warning("El modelo no admite thinking_level=%s; se desactiva.", level)
                    self._thinking_supported = False
                    use_thinking = False
                else:
                    raise
        if response is None:
            raise LLMServiceError(f"No se pudo completar {what}")

        parsed = response.parsed
        if isinstance(parsed, schema):
            return parsed
        try:
            return schema.model_validate_json(response.text or "")
        except ValidationError as exc:
            raise LLMServiceError("La respuesta del modelo no tiene el formato esperado.") from exc
