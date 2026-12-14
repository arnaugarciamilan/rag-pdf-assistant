"""Almacenamiento local de los PDF originales (para el visor del frontend)."""

from __future__ import annotations

import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)

_DOC_ID_RE = re.compile(r"^[a-f0-9]{32}$")


class PDFStorage:
    def __init__(self, base_path: str | Path) -> None:
        self.base = Path(base_path)
        self.base.mkdir(parents=True, exist_ok=True)

    def _path(self, doc_id: str) -> Path:
        # Los doc_id son uuid4().hex: validar evita rutas arbitrarias (path traversal).
        if not _DOC_ID_RE.fullmatch(doc_id):
            raise ValueError("doc_id no válido")
        return self.base / f"{doc_id}.pdf"

    def save(self, doc_id: str, data: bytes) -> None:
        self._path(doc_id).write_bytes(data)

    def get(self, doc_id: str) -> Path | None:
        try:
            path = self._path(doc_id)
        except ValueError:
            return None
        return path if path.is_file() else None

    def delete(self, doc_id: str) -> None:
        try:
            self._path(doc_id).unlink(missing_ok=True)
        except (ValueError, OSError) as exc:
            logger.warning("No se pudo borrar el PDF de %s: %s", doc_id, exc)
