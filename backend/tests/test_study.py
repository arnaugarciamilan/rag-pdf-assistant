from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import FakeLLM


def test_study_without_documents_returns_400(client: TestClient) -> None:
    res = client.post("/api/study/flashcards", json={})
    assert res.status_code == 400
    assert "No hay contenido" in res.json()["detail"]


def test_flashcards_deduplicate_and_attach_verified_sources(
    client: TestClient, fake_llm: FakeLLM, upload: Callable[..., dict[str, Any]]
) -> None:
    doc = upload()
    card = {
        "front": "¿Cuánto preaviso exige el contrato?",
        "back": "30 días naturales.",
        "chunk_ref": 1,
        "quote": "el preaviso de 30 dias naturales",
    }
    fake_llm.responses["LLMFlashcards"] = {
        "cards": [
            card,
            {**card, "front": "¿cuánto preaviso exige el contrato"},
            {**card, "back": ""},
        ]
    }
    res = client.post("/api/study/flashcards", json={"count": 5, "doc_ids": [doc["doc_id"]]})
    assert res.status_code == 200
    cards = res.json()["cards"]
    assert len(cards) == 1
    assert cards[0]["source"]["page_number"] == 1
    assert cards[0]["source"]["excerpt"] == "el preaviso de 30 dias naturales"


def test_study_prompt_includes_whole_document_in_reading_order(
    client: TestClient, fake_llm: FakeLLM, upload: Callable[..., dict[str, Any]]
) -> None:
    upload()
    fake_llm.responses["LLMFlashcards"] = {
        "cards": [{"front": "a?", "back": "b", "chunk_ref": 1, "quote": ""}]
    }
    client.post("/api/study/flashcards", json={"difficulty": "dificil"})
    prompt = fake_llm.calls_for("LLMFlashcards")[-1]["contents"]
    assert prompt.index("preaviso") < prompt.index("garantia")
    assert "Nivel difícil" in prompt


def test_quiz_shuffles_options_and_keeps_correct_answer(
    client: TestClient, fake_llm: FakeLLM, upload: Callable[..., dict[str, Any]]
) -> None:
    upload()
    good = {
        "question": "¿Cuántos días de preaviso hay?",
        "options": ["30 días", "15 días", "60 días", "90 días"],
        "correct_index": 0,
        "explanation": "La cláusula 5 fija 30 días.",
        "chunk_ref": 1,
        "quote": "el preaviso de 30 dias naturales",
    }
    fake_llm.responses["LLMQuiz"] = {
        "questions": [
            good,
            {**good, "question": "Sin opciones suficientes", "options": ["a", "b"]},
            {**good, "question": "Índice fuera de rango", "correct_index": 7},
            {**good, "question": "Opciones repetidas", "options": ["a", "a", "b", "c"]},
        ]
    }
    positions = set()
    for _ in range(12):
        res = client.post("/api/study/quiz", json={"count": 5})
        assert res.status_code == 200
        questions = res.json()["questions"]
        assert len(questions) == 1
        q = questions[0]
        assert q["options"][q["correct_index"]] == "30 días"
        positions.add(q["correct_index"])
    assert len(positions) > 1  # se barajan


def test_summary_maps_chunk_refs_to_sources(
    client: TestClient, fake_llm: FakeLLM, upload: Callable[..., dict[str, Any]]
) -> None:
    upload()
    fake_llm.responses["LLMSummary"] = {
        "title": "Contrato de servicios",
        "overview": "Resumen general [1].",
        "sections": [
            {"heading": "Resolución", "points": ["Preaviso de 30 días."], "chunk_refs": [1, 1, 42]},
            {"heading": "Vacía", "points": [], "chunk_refs": [2]},
        ],
        "key_concepts": ["Preaviso", "preaviso", "Garantía"],
    }
    body = client.post("/api/study/summary", json={}).json()
    assert body["overview"] == "Resumen general."
    assert [s["heading"] for s in body["sections"]] == ["Resolución"]
    assert len(body["sections"][0]["sources"]) == 1
    assert body["key_concepts"] == ["Preaviso", "Garantía"]


def test_glossary_is_sorted_and_deduplicated(
    client: TestClient, fake_llm: FakeLLM, upload: Callable[..., dict[str, Any]]
) -> None:
    upload()

    def term(name: str) -> dict[str, Any]:
        return {"term": name, "definition": f"Definición de {name}.", "chunk_ref": 2, "quote": ""}

    fake_llm.responses["LLMGlossary"] = {
        "terms": [term("Preaviso"), term("garantía"), term("preaviso")]
    }
    terms = client.post("/api/study/glossary", json={}).json()["terms"]
    assert [t["term"] for t in terms] == ["garantía", "Preaviso"]
    assert terms[0]["source"]["page_number"] == 2


def test_topic_uses_semantic_retrieval(
    client: TestClient, fake_llm: FakeLLM, upload: Callable[..., dict[str, Any]]
) -> None:
    upload()
    fake_llm.responses["LLMGlossary"] = {"terms": []}
    res = client.post("/api/study/glossary", json={"topic": "garantia"})
    assert res.status_code == 502  # glosario vacío → error claro
    prompt = fake_llm.calls_for("LLMGlossary")[-1]["contents"]
    assert "Céntrate en este tema: garantia" in prompt


@pytest.mark.parametrize("count", [0, 41])
def test_count_is_validated(client: TestClient, count: int) -> None:
    assert client.post("/api/study/quiz", json={"count": count}).status_code == 422
