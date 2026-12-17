import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 100  # содержимое не важно: заглушка OCR его не разбирает


@pytest.fixture
def client(tmp_path):
    settings = Settings(storage_dir=tmp_path / "storage", max_upload_mb=1, max_pages=3)
    with TestClient(create_app(settings)) as c:
        c.storage = settings.storage_dir
        yield c


def upload(client, n=1, content_type="image/jpeg", data=JPEG):
    files = [("files", (f"p{i}.jpg", data, content_type)) for i in range(n)]
    return client.post("/notes", files=files)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "ocr_engine": "stub", "llm_provider": "stub"}


def test_upload_and_get(client):
    r = upload(client, n=2)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "ready" and body["pages"] == 2
    note_id = body["note_id"]
    assert len(list((client.storage / note_id).iterdir())) == 2

    d = client.get(f"/notes/{note_id}").json()
    assert d["note_id"] == note_id
    assert [p["index"] for p in d["pages"]] == [0, 1]
    assert all(p["ocr_engine"] == "stub" and "заглушка OCR" in p["text"] for p in d["pages"])
    assert d["text"] and d["subject"] is None and d["topic"] is None and d["summary"] is None


def test_upload_rejects_non_image(client):
    assert upload(client, content_type="application/pdf").status_code == 415


def test_upload_rejects_too_large(client):
    assert upload(client, data=b"x" * (1024 * 1024 + 1)).status_code == 413


def test_upload_rejects_too_many_pages(client):
    assert upload(client, n=4).status_code == 413


def test_upload_requires_files(client):
    assert client.post("/notes").status_code == 422


def test_list_and_search(client):
    upload(client)
    upload(client)
    r = client.get("/notes").json()
    assert r["total"] == 2 and len(r["items"]) == 2
    assert client.get("/notes", params={"q": "ЗАГЛУШКА"}).json()["total"] == 2
    assert client.get("/notes", params={"q": "нет такого текста"}).json()["total"] == 0
    assert client.get("/notes", params={"subject": "physics"}).json()["total"] == 0


def test_chat_format_matches_contract(client):
    note_id = upload(client).json()["note_id"]
    r = client.post(f"/notes/{note_id}/chat", json={"question": "Что такое энтропия?"})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"answer", "sources", "answerable"}
    assert body["answerable"] is False and body["sources"] == []


def test_chat_retrieves_evidence_and_refuses_unknown(client):
    note_id = upload(client).json()["note_id"]
    note = client.app.state.store.get(note_id)
    note.pages[0].text = "Алгоритм сортировки — это алгоритм для упорядочивания элементов в списке. Машина Холлерита использовалась для обработки данных."
    hit = client.post(f"/notes/{note_id}/chat", json={"question": "Что такое алгоритм сортировки?"}).json()
    assert hit["answerable"] is True
    assert hit["sources"][0]["page"] == 0
    assert "упорядочивания" in hit["answer"]
    miss = client.post(f"/notes/{note_id}/chat", json={"question": "Сколько стоила машина Холлерита?"}).json()
    assert miss["answerable"] is False and miss["sources"] == []


def test_chat_empty_question(client):
    note_id = upload(client).json()["note_id"]
    assert client.post(f"/notes/{note_id}/chat", json={"question": ""}).status_code == 422


def test_delete_removes_note_and_photos(client):
    note_id = upload(client).json()["note_id"]
    assert client.delete(f"/notes/{note_id}").status_code == 204
    assert not (client.storage / note_id).exists()
    assert client.get(f"/notes/{note_id}").status_code == 404
    assert client.delete(f"/notes/{note_id}").status_code == 404


def test_unknown_note(client):
    assert client.get("/notes/nope").status_code == 404
    assert client.post("/notes/nope/chat", json={"question": "?"}).status_code == 404


def test_llm_stub_and_unknown_provider(tmp_path):
    from app.services.llm import ChatMessage, get_llm_provider

    s = Settings(storage_dir=tmp_path / "s")
    r = get_llm_provider(s).complete([ChatMessage("user", "привет")])
    assert r.provider == "stub" and "заглушка LLM" in r.text
    with pytest.raises(ValueError):
        get_llm_provider(Settings(storage_dir=tmp_path / "s", llm_provider="nope"))


def test_gigachat_requires_credentials(tmp_path, monkeypatch):
    from app.services.llm import LLMError, get_llm_provider

    monkeypatch.delenv("GIGACHAT_CREDENTIALS", raising=False)
    s = Settings(_env_file=None, storage_dir=tmp_path / "s", llm_provider="gigachat")
    with pytest.raises(LLMError):
        get_llm_provider(s)
    monkeypatch.setenv("GIGACHAT_CREDENTIALS", "x")
    s = Settings(_env_file=None, storage_dir=tmp_path / "s", llm_provider="gigachat")
    assert get_llm_provider(s).name == "gigachat"

