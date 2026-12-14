from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient

from storage import PDFStorage
from tests.conftest import make_pdf


def test_health(client: TestClient) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_upload_list_and_download(
    client: TestClient, upload: Callable[..., dict[str, Any]]
) -> None:
    doc = upload()
    assert doc["num_pages"] == 2
    assert doc["num_chunks"] >= 2
    assert doc["has_file"] is True

    listed = client.get("/api/documents").json()
    assert [d["doc_id"] for d in listed] == [doc["doc_id"]]

    pdf = client.get(f"/api/documents/{doc['doc_id']}/file")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")


def test_upload_reports_invalid_files_without_failing_valid_ones(client: TestClient) -> None:
    res = client.post(
        "/api/upload",
        files=[
            ("files", ("bueno.pdf", make_pdf(["Texto de prueba suficiente."]), "application/pdf")),
            ("files", ("malo.pdf", b"no soy un pdf", "application/pdf")),
            ("files", ("notas.txt", b"hola", "text/plain")),
        ],
    )
    assert res.status_code == 200
    body = res.json()
    assert len(body["documents"]) == 1
    assert {e["filename"] for e in body["errors"]} == {"malo.pdf", "notas.txt"}


def test_upload_only_invalid_files_returns_422(client: TestClient) -> None:
    res = client.post("/api/upload", files=[("files", ("malo.pdf", b"nope", "application/pdf"))])
    assert res.status_code == 422


def test_pdf_without_text_is_rejected(client: TestClient) -> None:
    res = client.post(
        "/api/upload", files=[("files", ("vacio.pdf", make_pdf([""]), "application/pdf"))]
    )
    assert res.status_code == 422
    assert "texto" in res.json()["detail"]


def test_delete_removes_vectors_and_file(
    client: TestClient, upload: Callable[..., dict[str, Any]]
) -> None:
    doc = upload()
    res = client.delete(f"/api/documents/{doc['doc_id']}")
    assert res.status_code == 200
    assert res.json()["deleted_chunks"] == doc["num_chunks"]
    assert client.get("/api/documents").json() == []
    assert client.get(f"/api/documents/{doc['doc_id']}/file").status_code == 404
    assert client.delete(f"/api/documents/{doc['doc_id']}").status_code == 404


def test_file_endpoint_rejects_path_traversal(client: TestClient) -> None:
    assert client.get("/api/documents/..%2F..%2Fetc%2Fpasswd/file").status_code == 404


def test_storage_validates_doc_ids(tmp_path: Any) -> None:
    storage = PDFStorage(tmp_path)
    assert storage.get("../../secreto") is None
    storage.save("a" * 32, b"%PDF-1.7")
    assert storage.get("a" * 32) is not None
