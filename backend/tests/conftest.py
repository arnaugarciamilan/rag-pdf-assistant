"""Fixtures compartidas: un doble de Gemini determinista y una app aislada por test."""

from __future__ import annotations

import hashlib
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pymupdf
import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import Settings
from main import create_app

DIM = 64


def fake_vector(text: str) -> list[float]:
    """Bolsa de palabras con hashing: textos con palabras en común quedan cerca."""
    vec = [0.0] * DIM
    for word in text.lower().split():
        word = word.strip(".,;:¿?¡!()\"'")
        if word:
            vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % DIM] += 1.0
    if not any(vec):
        vec[0] = 1.0
    return vec


@dataclass
class FakeLLM:
    """Implementa la interfaz `LLMClient`. Las respuestas se configuran por nombre de esquema."""

    responses: dict[str, Any] = field(default_factory=dict)
    calls: list[dict[str, Any]] = field(default_factory=list)

    def embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        return [fake_vector(t) for t in texts]

    def generate(
        self,
        contents: str,
        system: str,
        schema: type[BaseModel],
        what: str,
        *,
        temperature: float | None = None,
        thinking: bool = True,
    ) -> Any:
        self.calls.append({"schema": schema.__name__, "contents": contents, "what": what})
        response = self.responses.get(schema.__name__)
        if response is None:
            raise AssertionError(f"FakeLLM sin respuesta configurada para {schema.__name__}")
        if callable(response):
            response = response(contents)
        if isinstance(response, Exception):
            raise response
        return schema.model_validate(response)

    def calls_for(self, schema_name: str) -> list[dict[str, Any]]:
        return [c for c in self.calls if c["schema"] == schema_name]


def make_pdf(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


CONTRACT_PAGES = [
    "Contrato de servicios. Clausula 5: el preaviso de 30 dias naturales es obligatorio "
    "para resolver el contrato.",
    "Clausula 8: la garantia cubre defectos de fabricacion durante dos años desde la entrega.",
]


@pytest.fixture
def fake_llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        gemini_api_key="test",
        chroma_path=str(tmp_path / "chroma"),
        storage_path=str(tmp_path / "pdfs"),
        collection_name="test",
        thinking_level="",
    )


@pytest.fixture
def client(settings: Settings, fake_llm: FakeLLM) -> Iterator[TestClient]:
    app = create_app(settings, fake_llm)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def upload(client: TestClient) -> Callable[..., dict[str, Any]]:
    def _upload(pages: list[str] | None = None, name: str = "contrato.pdf") -> dict[str, Any]:
        pdf = make_pdf(pages or CONTRACT_PAGES)
        res = client.post("/api/upload", files=[("files", (name, pdf, "application/pdf"))])
        assert res.status_code == 200, res.text
        doc: dict[str, Any] = res.json()["documents"][0]
        return doc

    return _upload
