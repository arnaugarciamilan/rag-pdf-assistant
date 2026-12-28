"""Errores de dominio. `main.py` los traduce a códigos HTTP en un único handler."""


class RAGError(Exception):
    """Error base de la aplicación."""

    status_code: int = 500


class ConfigurationError(RAGError):
    """Falta configuración (p. ej. GEMINI_API_KEY)."""

    status_code = 500


class DocumentProcessingError(RAGError):
    """El PDF no se puede leer o no contiene texto."""

    status_code = 422


class DocumentNotFoundError(RAGError):
    """El doc_id no existe en el índice o su archivo no está disponible."""

    status_code = 404


class EmptyContextError(RAGError):
    """No hay contenido indexado para la operación solicitada."""

    status_code = 400


class LLMServiceError(RAGError):
    """Fallo al llamar a la API de Gemini o respuesta con formato inválido."""

    status_code = 502


class ModelUnavailableError(LLMServiceError):
    """El modelo está sin cuota o saturado (429/5xx); otro modelo sí podría responder."""

    status_code = 503


class UsageLimitError(RAGError):
    """Se ha superado un límite de uso de la demo pública (documentos, páginas…)."""

    status_code = 403


class RateLimitError(RAGError):
    """Demasiadas peticiones en poco tiempo."""

    status_code = 429
