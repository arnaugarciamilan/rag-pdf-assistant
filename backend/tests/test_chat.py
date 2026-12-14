from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient

from errors import LLMServiceError
from tests.conftest import FakeLLM


def answer(text: str, citations: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {"answer": text, "citations": citations or []}


def test_citation_is_verified_against_the_chunk(
    client: TestClient, fake_llm: FakeLLM, upload: Callable[..., dict[str, Any]]
) -> None:
    doc = upload()
    fake_llm.responses["LLMAnswer"] = answer(
        "El preaviso es de **30 días** [1].",
        [{"chunk_ref": 1, "quote": "el preaviso de 30 dias naturales"}],
    )
    res = client.post("/api/chat", json={"question": "¿Cuál es el preaviso?"})
    assert res.status_code == 200
    body = res.json()
    assert body["answer"] == "El preaviso es de **30 días**."  # sin marcadores [n]
    src = body["sources"][0]
    assert src["doc_id"] == doc["doc_id"]
    assert src["filename"] == "contrato.pdf"
    assert src["page_number"] == 1
    assert src["excerpt"] == "el preaviso de 30 dias naturales"


def test_invented_quote_falls_back_to_real_chunk_text(
    client: TestClient, fake_llm: FakeLLM, upload: Callable[..., dict[str, Any]]
) -> None:
    upload()
    fake_llm.responses["LLMAnswer"] = answer(
        "Son 30 días.", [{"chunk_ref": 1, "quote": "texto que no aparece en el documento"}]
    )
    src = client.post("/api/chat", json={"question": "preaviso"}).json()["sources"][0]
    assert "texto que no aparece" not in src["excerpt"]
    assert "preaviso" in src["excerpt"].lower()


def test_citations_to_unknown_fragments_are_dropped(
    client: TestClient, fake_llm: FakeLLM, upload: Callable[..., dict[str, Any]]
) -> None:
    upload()
    fake_llm.responses["LLMAnswer"] = answer("Algo.", [{"chunk_ref": 99, "quote": "x" * 20}])
    assert client.post("/api/chat", json={"question": "preaviso"}).json()["sources"] == []


def test_history_triggers_planner_and_uses_rewritten_query(
    client: TestClient, fake_llm: FakeLLM, upload: Callable[..., dict[str, Any]]
) -> None:
    upload()
    fake_llm.responses["SearchPlan"] = {
        "needs_documents": True,
        "search_query": "garantia defectos de fabricacion",
    }
    fake_llm.responses["LLMAnswer"] = answer("Dos años.")
    history = [
        {"role": "user", "content": "¿Cuál es el preaviso?"},
        {"role": "assistant", "content": "30 días."},
    ]
    res = client.post("/api/chat", json={"question": "¿y la garantía?", "history": history})
    assert res.status_code == 200
    prompt = fake_llm.calls_for("LLMAnswer")[-1]["contents"]
    assert "HISTORIAL RECIENTE" in prompt
    assert "garantia cubre defectos" in prompt  # recuperó con la consulta reescrita


def test_small_talk_skips_retrieval(
    client: TestClient, fake_llm: FakeLLM, upload: Callable[..., dict[str, Any]]
) -> None:
    upload()
    fake_llm.responses["SearchPlan"] = {"needs_documents": False, "search_query": "gracias"}
    fake_llm.responses["LLMAnswer"] = answer("¡De nada!")
    history = [{"role": "user", "content": "hola"}, {"role": "assistant", "content": "¡Hola!"}]
    res = client.post("/api/chat", json={"question": "gracias", "history": history})
    assert res.json() == {"answer": "¡De nada!", "sources": []}
    assert "no se ha recuperado" in fake_llm.calls_for("LLMAnswer")[-1]["contents"]


def test_planner_failure_falls_back_to_original_question(
    client: TestClient, fake_llm: FakeLLM, upload: Callable[..., dict[str, Any]]
) -> None:
    upload()
    fake_llm.responses["SearchPlan"] = LLMServiceError("caído")
    fake_llm.responses["LLMAnswer"] = answer("30 días.")
    history = [{"role": "user", "content": "hola"}]
    res = client.post("/api/chat", json={"question": "preaviso", "history": history})
    assert res.status_code == 200


def test_llm_errors_map_to_502(
    client: TestClient, fake_llm: FakeLLM, upload: Callable[..., dict[str, Any]]
) -> None:
    upload()
    fake_llm.responses["LLMAnswer"] = LLMServiceError("Gemini no responde")
    res = client.post("/api/chat", json={"question": "preaviso"})
    assert res.status_code == 502
    assert "Gemini" in res.json()["detail"]


def test_empty_question_is_rejected(client: TestClient) -> None:
    assert client.post("/api/chat", json={"question": "   "}).status_code == 400
