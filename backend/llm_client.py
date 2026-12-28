"""Cliente de Gemini: embeddings y generación con salida estructurada, reintentos y
modelo de reserva y gestión del nivel de razonamiento."""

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
from errors import ConfigurationError, LLMServiceError, ModelUnavailableError, RAGError

logger = logging.getLogger(__name__)

T = TypeVar("T")
M = TypeVar("M", bound=BaseModel)

EMBED_BATCH_SIZE = 100  # Límite de textos por llamada de embed_content
# Tras un fallo del modelo principal se va directo al de reserva durante este tiempo.
PRIMARY_PAUSE_SECONDS = 300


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
        # Modelos que rechazan cada parámetro (se recuerda por separado para cada uno).
        self._no_thinking: set[str] = set()
        self._no_temperature: set[str] = set()
        self._primary_paused_until = 0.0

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
                    if code == 429:
                        raise ModelUnavailableError(
                            "Se ha agotado el límite de uso de Gemini. Inténtalo más tarde."
                        ) from exc
                    if retryable:
                        raise ModelUnavailableError(
                            "Gemini está saturado ahora mismo. Inténtalo en unos minutos."
                        ) from exc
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
        """Genera una respuesta validada contra `schema`. Si el modelo principal está sin
        cuota o saturado, usa el de reserva (cada modelo tiene su propia cuota)."""
        primary = self.settings.chat_model
        fallback = self.settings.chat_fallback_model.strip()
        if not fallback or fallback == primary:
            return self._generate_with(
                primary, contents, system, schema, what, temperature, thinking
            )
        if time.monotonic() >= self._primary_paused_until:
            try:
                # Un solo intento: hay otro modelo esperando.
                return self._generate_with(
                    primary, contents, system, schema, what, temperature, thinking, attempts=1
                )
            except ModelUnavailableError:
                self._primary_paused_until = time.monotonic() + PRIMARY_PAUSE_SECONDS
                logger.warning("%s no está disponible; se usa %s", primary, fallback)
        return self._generate_with(fallback, contents, system, schema, what, temperature, thinking)

    def _generate_with(
        self,
        model: str,
        contents: str,
        system: str,
        schema: type[M],
        what: str,
        temperature: float | None,
        thinking: bool,
        attempts: int = 4,
    ) -> M:
        """Llama a `model`. Si no admite el nivel de razonamiento o la temperatura, los deja
        de enviar (y lo recuerda) y reintenta."""
        level = self.settings.thinking_level.strip().lower()
        use_thinking = thinking and bool(level) and model not in self._no_thinking
        temp = self.settings.temperature if temperature is None else temperature

        def call(with_thinking: bool) -> types.GenerateContentResponse:
            config = types.GenerateContentConfig(
                system_instruction=system,
                # Los modelos Gemini 3.x más recientes ignoran o rechazan `temperature`.
                temperature=None if model in self._no_temperature else temp,
                response_mime_type="application/json",
                response_schema=schema,
                thinking_config=(
                    types.ThinkingConfig(thinking_level=level.upper()) if with_thinking else None
                ),
            )
            return self.client.models.generate_content(
                model=model, contents=contents, config=config
            )

        response: types.GenerateContentResponse | None = None
        for _ in range(3):  # como mucho: original, sin temperatura, sin razonamiento
            try:
                response = self._with_retry(lambda t=use_thinking: call(t), what, attempts)
                break
            except LLMServiceError as exc:
                message = str(exc).lower()
                if "temperature" in message and model not in self._no_temperature:
                    logger.warning("El modelo no admite `temperature`; se deja de enviar.")
                    self._no_temperature.add(model)
                elif use_thinking and "thinking" in message:
                    logger.warning("El modelo no admite thinking_level=%s; se desactiva.", level)
                    self._no_thinking.add(model)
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
