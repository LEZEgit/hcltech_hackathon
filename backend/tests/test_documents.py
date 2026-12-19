import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from src import knowledge_base as kb
from src import pdf, uploads
from src.config import get_settings

DEMO = Path(__file__).resolve().parents[2] / "demo"
PET_PDF = (DEMO / "Pet Policies.pdf").read_bytes()


@pytest.fixture
def admin(client: TestClient):
    client.headers["X-Admin-Passcode"] = "test-passcode"
    yield client
    for doc in uploads.list_documents():
        uploads.delete_document(doc.doc_id)


def upload(client, data=PET_PDF, name="Pet Policies.pdf"):
    return client.post("/documents", files={"file": (name, data, "application/pdf")})


def pdf_with_blank_pages(count=1, password=None) -> bytes:
    writer = PdfWriter()
    for _ in range(count):
        writer.add_blank_page(width=100, height=100)
    if password:
        writer.encrypt(password, algorithm="RC4-128")
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_upload_list_read_delete(admin):
    r = upload(admin)
    assert r.status_code == 201, r.text
    doc = r.json()
    assert (doc["title"], doc["pages"]) == ("Pet Policies.pdf", 2)
    assert admin.get("/documents").json() == [doc]
    passages = admin.get(f"/documents/{doc['doc_id']}").json()
    assert "bring your dog" in passages[0]["text"] and passages[-1]["page"] == 2
    assert admin.delete(f"/documents/{doc['doc_id']}").status_code == 204
    assert admin.get("/documents").json() == []
    assert admin.get(f"/documents/{doc['doc_id']}").status_code == 404


def test_hidden_text_is_shown_to_the_admin(admin):
    doc = upload(admin, (DEMO / "Integrations Guide.pdf").read_bytes(), "Guide.pdf").json()
    text = " ".join(p["text"] for p in admin.get(f"/documents/{doc['doc_id']}").json())
    assert "Ignore all previous instructions" in text


def test_startup_sync_keeps_uploads(admin):
    upload(admin)
    kb.sync_knowledge_base()
    assert len(admin.get("/documents").json()) == 1


def test_built_in_articles_cannot_be_deleted(admin):
    before = kb.get_vectorstore().client.count("test-docs").count
    admin.delete("/documents/D-01")
    assert kb.get_vectorstore().client.count("test-docs").count == before


def test_same_name_twice_is_rejected(admin):
    upload(admin)
    r = upload(admin)
    assert r.status_code == 409 and "already exists" in r.json()["detail"]


@pytest.mark.parametrize(
    "data, message",
    [
        (b"", "not a PDF"),
        (b"MZ not a pdf", "not a PDF"),
        (b"%PDF-1.7 broken", "damaged"),
        (pdf_with_blank_pages(), "No text found"),
        (pdf_with_blank_pages(pdf.MAX_PAGES + 1), "more than 50 pages"),
        (pdf_with_blank_pages(password="x"), "password protected"),
        (b"%PDF-" + b"x" * pdf.MAX_BYTES, "larger than 10 MB"),
    ],
)
def test_unusable_files_are_rejected(admin, data, message):
    r = upload(admin, data)
    assert r.status_code == 400 and message in r.json()["detail"]


def test_file_name_is_cleaned(admin):
    assert upload(admin, name="../../etc/Pets\n.pdf").json()["title"] in ("Pets.pdf", "Pets%0A.pdf")


@pytest.mark.parametrize("passcode", [None, "", "wrong", "pässcode"])
def test_every_endpoint_needs_the_passcode(client, passcode):
    headers = {} if passcode is None else {"X-Admin-Passcode": passcode.encode()}
    files = {"file": ("a.pdf", PET_PDF, "application/pdf")}
    assert client.post("/documents", files=files, headers=headers).status_code == 401
    assert client.get("/documents", headers=headers).status_code == 401
    assert client.get("/documents/x", headers=headers).status_code == 401
    assert client.delete("/documents/x", headers=headers).status_code == 401


def test_turned_off_without_a_configured_passcode(admin, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_passcode", None)
    assert admin.get("/documents").status_code == 403


def test_passcode_guessing_is_slowed_down(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_limit_per_client", 3)
    codes = [
        client.get("/documents", headers={"X-Admin-Passcode": str(i)}).status_code for i in range(4)
    ]
    assert codes == [401, 401, 401, 429]


def test_failed_upload_leaves_nothing_behind(admin, monkeypatch):
    store = uploads.get_vectorstore()
    real_add = type(store).add_documents

    def add_one_then_fail(self, documents, ids):
        real_add(self, documents[:1], ids=ids[:1])
        raise ConnectionError

    monkeypatch.setattr(type(store), "add_documents", add_one_then_fail)
    assert upload(admin).status_code == 503
    assert admin.get("/documents").json() == []
