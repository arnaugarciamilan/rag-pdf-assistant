"""Utilidades de texto puras (sin dependencias externas): chunking y verificación de citas."""

from __future__ import annotations

import re

_WS_RE = re.compile(r"\s+")
REF_RE = re.compile(r"\s*\[(\d+)\]")
MAX_EXCERPT_CHARS = 350


def normalize_whitespace(text: str) -> str:
    return _WS_RE.sub(" ", text).strip()


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 150) -> list[str]:
    """Divide el texto en chunks de ~chunk_size caracteres con solapamiento,
    sin cortar palabras por la mitad."""
    if chunk_size <= 0:
        raise ValueError("chunk_size debe ser positivo")
    if not 0 <= overlap < chunk_size:
        raise ValueError("overlap debe estar entre 0 y chunk_size - 1")

    text = normalize_whitespace(text)
    if not text:
        return []

    chunks: list[str] = []
    n = len(text)
    start = 0
    while start < n:
        end = min(start + chunk_size, n)
        if end < n:
            # Retrocede hasta el último espacio para no partir palabras.
            last_space = text.rfind(" ", start, end)
            if last_space > start:
                end = last_space
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= n:
            break

        # Siguiente inicio: `overlap` caracteres antes del final, alineado al inicio de palabra.
        next_start = max(end - overlap, start + 1)
        if text[next_start - 1] != " ":
            space = text.find(" ", next_start, end)
            next_start = space + 1 if space != -1 else end
        while next_start < n and text[next_start] == " ":
            next_start += 1
        start = next_start
    return chunks


def find_verbatim(quote: str, chunk: str) -> str | None:
    """Devuelve el fragmento EXACTO del chunk que coincide con la cita (sin distinguir
    mayúsculas ni espacios), o None si la cita no aparece literalmente en el chunk."""
    q = normalize_whitespace(quote).strip(" \"'“”«»….")
    if len(q) < 8:
        return None
    idx = chunk.lower().find(q.lower())
    if idx == -1:
        return None
    return chunk[idx : idx + len(q)]


def truncate_excerpt(text: str, limit: int = MAX_EXCERPT_CHARS) -> str:
    if len(text) <= limit:
        return text
    cut = text.rfind(" ", 0, limit)
    return text[: cut if cut > 0 else limit].rstrip() + "…"


def strip_ref_markers(text: str) -> str:
    """Elimina marcadores tipo [1] que el modelo pueda dejar en el texto."""
    return REF_RE.sub("", text).strip()
