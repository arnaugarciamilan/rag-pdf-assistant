"""Modo demo pública: aislamiento por sesión, límites y frontend servido por FastAPI."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from config import Settings
from limits import RateLimiter
from main import create_app
from tests.conftest import CONTRACT_PAGES, FakeLLM, make_pdf

ALICE = {"X-Session-Id": "alice-0000-0000-0000"}
BOB = {"X-Session-Id": "bob-00000-0000-0000"}


@pytest.fixture
def demo_settings(settings: Settings) -> Settings:
    return settings.model_copy(
        update={
            "demo_mode": True,
            "max_docs_per_session": 2,
            "max_pages_per_doc": 5,
            "rate_limit_per_minute": 3,
        }
    )


@pytest.fixture
def demo(demo_settings: Settings, fake_llm: FakeLLM) -> Iterator[TestClient]:
    fake_llm.responses["LLMAnswer"] = {"answer": "Respuesta.", "citations": []}
    with TestClient(create_app(demo_settings, fake_llm)) as c:
        yield c


def upload(client: TestClient, headers: dict[str, str], pages: list[str] | None = None) -> Any:
    pdf = make_pdf(pages or CONTRACT_PAGES)
    return client.post(
        "/api/upload", files=[("files", ("doc.pdf", pdf, "application/pdf"))], headers=headers
    )


def test_health_reports_demo_limits(demo: TestClient) -> None:
    body = demo.get("/api/health").json()
    assert body["demo_mode"] is True
    assert body["limits"]["max_docs"] == 2


def test_session_header_is_required(demo: TestClient) -> None:
    assert demo.get("/api/documents").status_code == 400
    assert demo.get("/api/documents", headers={"X-Session-Id": "corto"}).status_code == 400


def test_visitors_are_isolated(demo: TestClient, fake_llm: FakeLLM) -> None:
    doc = upload(demo, ALICE).json()["documents"][0]
    doc_id = doc["doc_id"]

    assert [d["doc_id"] for d in demo.get("/api/documents", headers=ALICE).json()] == [doc_id]
    assert demo.get("/api/documents", headers=BOB).json() == []

    # Bob no puede ver, descargar ni borrar el PDF de Alice.
    assert demo.get(f"/api/documents/{doc_id}/file", headers=BOB).status_code == 404
    assert demo.get(f"/api/documents/{doc_id}/file?sid={ALICE['X-Session-Id']}").status_code == 200
    assert demo.delete(f"/api/documents/{doc_id}", headers=BOB).status_code == 404

    # El chat de Bob no recupera fragmentos de Alice; el de Alice sí.
    demo.post("/api/chat", json={"question": "preaviso"}, headers=BOB)
    assert "no se ha recuperado" in fake_llm.calls_for("LLMAnswer")[-1]["contents"]
    demo.post("/api/chat", json={"question": "preaviso"}, headers=ALICE)
    assert "preaviso de 30 dias" in fake_llm.calls_for("LLMAnswer")[-1]["contents"]

    # El modo estudio de Bob no tiene material.
    assert demo.post("/api/study/glossary", json={}, headers=BOB).status_code == 400

    assert demo.delete(f"/api/documents/{doc_id}", headers=ALICE).status_code == 200


def test_document_limit_per_session(demo: TestClient) -> None:
    assert upload(demo, ALICE).status_code == 200
    assert upload(demo, ALICE).status_code == 200
    third = upload(demo, ALICE)
    assert third.status_code == 422
    assert "2 PDFs" in third.json()["detail"]
    assert upload(demo, BOB).status_code == 200  # el límite es por visitante


def test_page_limit(demo: TestClient) -> None:
    res = upload(demo, ALICE, pages=[f"Página {i} con texto." for i in range(6)])
    assert res.status_code == 422
    assert "máximo en esta demo es 5" in res.json()["detail"]


def test_rate_limit_per_session(demo: TestClient) -> None:
    upload(demo, ALICE)
    codes = [
        demo.post("/api/chat", json={"question": "preaviso"}, headers=ALICE).status_code
        for _ in range(4)
    ]
    assert codes == [200, 200, 200, 429]
    assert demo.post("/api/chat", json={"question": "hola"}, headers=BOB).status_code == 200


def test_rate_limiter_window_and_daily_cap() -> None:
    limiter = RateLimiter(per_minute=2, daily_cap=0)
    limiter.check("a", now=0)
    limiter.check("a", now=1)
    with pytest.raises(Exception, match="Espera"):
        limiter.check("a", now=2)
    limiter.check("a", now=61)  # la ventana se ha desplazado

    capped = RateLimiter(per_minute=0, daily_cap=2)
    capped.check("a")
    capped.check("b")
    with pytest.raises(Exception, match="límite de uso de hoy"):
        capped.check("c")


def test_local_mode_does_not_need_session(client: TestClient) -> None:
    assert client.get("/api/documents").status_code == 200


def test_serves_frontend_with_spa_fallback(
    settings: Settings, fake_llm: FakeLLM, tmp_path: Path
) -> None:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>DocChat</html>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    (dist / "favicon.svg").write_text("<svg/>")

    app = create_app(settings.model_copy(update={"static_dir": str(dist)}), fake_llm)
    with TestClient(app) as c:
        assert c.get("/").text == "<html>DocChat</html>"
        assert c.get("/estudio/cualquier/ruta").text == "<html>DocChat</html>"
        assert c.get("/assets/app.js").text == "console.log(1)"
        assert c.get("/favicon.svg").text == "<svg/>"
        assert c.get("/api/health").json()["status"] == "ok"
        assert c.get("/api/no-existe").status_code == 404
        assert "DocChat" in c.get("/..%2F..%2Fetc%2Fpasswd").text  # no sale de dist
