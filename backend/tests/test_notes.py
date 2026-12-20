import json
import sys
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.services import llm
from app.services.ocr import OCRResult, StubOCREngine
from app.storage import NoteStore

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 100  # содержимое не важно: заглушка OCR его не разбирает


@pytest.fixture
def app_factory(tmp_path, monkeypatch):
    monkeypatch.setenv("NOTES_STORAGE_DIR", str(tmp_path / "default-app"))
    monkeypatch.setenv("NOTES_OCR_ENGINE", "stub")
    monkeypatch.setenv("NOTES_LLM_PROVIDER", "stub")
    from app.main import create_app

    return create_app


@pytest.fixture
def client(tmp_path, app_factory):
    settings = Settings(storage_dir=tmp_path / "storage", max_upload_mb=1, max_pages=3)
    with TestClient(app_factory(settings)) as c:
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


def test_subject_uses_all_pages_and_survives_restart(tmp_path, monkeypatch, app_factory):
    seen = []
    loaded = []

    def load_artifact(path):
        loaded.append(path)
        return {
            "pipeline": SimpleNamespace(predict=predict),
            "labels": {"phys": "Физика"},
        }

    def predict(texts):
        seen.extend(texts)
        return ["phys"]

    def recognize(self, data):
        text = data.decode()
        return OCRResult(text=text, engine="stub", confidence=None)

    monkeypatch.setitem(sys.modules, "joblib", SimpleNamespace(load=load_artifact))
    monkeypatch.setattr(StubOCREngine, "recognize", recognize)
    model_path = tmp_path / "subject.joblib"
    storage_dir = tmp_path / "storage"
    with TestClient(app_factory(Settings(storage_dir=storage_dir, subject_model_path=model_path))) as client:
        assert loaded == [model_path]
        files = [
            ("files", ("first.jpg", b"first page", "image/jpeg")),
            ("files", ("second.jpg", b"second page", "image/jpeg")),
        ]
        response = client.post("/notes", files=files)
        assert response.status_code == 201
        note_id = response.json()["note_id"]
        empty_id = upload(client, n=2, data=b"  ").json()["note_id"]
        assert client.get(f"/notes/{empty_id}").json()["subject"] is None
        assert seen == ["first page\n\nsecond page"]
        assert loaded == [model_path]

    with TestClient(app_factory(Settings(storage_dir=storage_dir))) as client:
        detail = client.get(f"/notes/{note_id}").json()
        assert detail["status"] == "ready"
        assert detail["text"] == seen[0]
        assert detail["subject"] == "Физика" and detail["topic"] is None
        items = client.get("/notes", params={"subject": "Физика"}).json()["items"]
        assert [(item["note_id"], item["subject"], item["topic"]) for item in items] == [(note_id, "Физика", None)]


@pytest.mark.parametrize("failure_stage", ["load", "predict"])
def test_subject_failure_preserves_ocr(tmp_path, monkeypatch, app_factory, failure_stage):
    def fail(_):
        raise ValueError("Модель недоступна")

    def load_artifact(path):
        if failure_stage == "load":
            return fail(path)
        return {"pipeline": SimpleNamespace(predict=fail)}

    monkeypatch.setitem(sys.modules, "joblib", SimpleNamespace(load=load_artifact))
    settings = Settings(storage_dir=tmp_path, subject_model_path=tmp_path / "subject.joblib")
    with TestClient(app_factory(settings)) as client:
        response = upload(client)
        assert response.status_code == 201
        detail = client.get(f"/notes/{response.json()['note_id']}").json()
        assert detail["status"] == "ready"
        assert detail["text"] and detail["pages"][0]["ocr_engine"] == "stub"
        assert detail["subject"] is None and detail["topic"] is None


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
    client.app.state.store.save_result(note)
    hit = client.post(f"/notes/{note_id}/chat", json={"question": "Что такое алгоритм сортировки?"}).json()
    assert hit["answerable"] is True
    assert hit["sources"][0]["page"] == 0
    assert "упорядочивания" in hit["answer"]
    miss = client.post(f"/notes/{note_id}/chat", json={"question": "Сколько стоила машина Холлерита?"}).json()
    assert miss["answerable"] is False and miss["sources"] == []


def test_chat_empty_question(client):
    note_id = upload(client).json()["note_id"]
    assert client.post(f"/notes/{note_id}/chat", json={"question": ""}).status_code == 422


@pytest.mark.parametrize(
    ("provider_result", "expected_status"),
    [
        ("упорядочивания элементов", 200),
        ("НЕТ_ОТВЕТА", 200),
        ("текст вне источника", 502),
        ("пустой список ответов", 502),
        ("сбой", 502),
        ("таймаут", 504),
    ],
)
def test_local_chat_provider(client, monkeypatch, provider_result, expected_status):
    fragment = "Алгоритм сортировки используется для упорядочивания элементов."
    question = "Что такое алгоритм сортировки?"
    ids = []
    for text in (fragment, "Калибровочный код спектрометра — ЛАЗУРЬ-724."):
        note_id = upload(client).json()["note_id"]
        note = client.app.state.store.get(note_id)
        note.pages[0].text = text
        client.app.state.store.save_result(note)
        ids.append(note_id)

    requests = []

    def respond(request):
        requests.append(json.loads(request.content))
        assert str(request.url) == "http://127.0.0.1:8080/v1/chat/completions"
        if provider_result == "таймаут":
            raise httpx.ReadTimeout("diagnostic", request=request)
        if provider_result == "сбой":
            return httpx.Response(503, text="diagnostic")
        choices = [] if provider_result == "пустой список ответов" else [
            {"message": {"content": provider_result}, "finish_reason": "stop"}
        ]
        return httpx.Response(200, json={"choices": choices})

    http_client = httpx.Client
    monkeypatch.setattr(llm.httpx, "Client", lambda **kw: http_client(transport=httpx.MockTransport(respond), **kw))
    client.app.state.llm = llm.LlamaCppProvider(Settings(_env_file=None))
    path = f"/notes/{ids[0]}/chat"

    for miss in ("Какова цена?", "Какой калибровочный код спектрометра?"):
        response = client.post(path, json={"question": miss})
        assert response.status_code == 200
        assert response.json()["answerable"] is False
        assert response.json()["sources"] == []
    assert requests == []

    response = client.post(path, json={"question": question})
    assert response.status_code == expected_status
    assert len(requests) == 1
    assert json.loads(requests[0]["messages"][1]["content"]) == {"question": question, "page": 0, "fragment": fragment}
    if provider_result == "упорядочивания элементов":
        assert response.json() == {
            "answer": provider_result,
            "answerable": True,
            "sources": [{"page": 0, "fragment": fragment}],
        }
    elif provider_result == "НЕТ_ОТВЕТА":
        assert response.json()["answerable"] is False
        assert response.json()["sources"] == []
    else:
        assert set(response.json()) == {"detail"}
        assert "diagnostic" not in response.json()["detail"]


def test_delete_removes_note_and_photos(client):
    note_id = upload(client).json()["note_id"]
    assert client.delete(f"/notes/{note_id}").status_code == 204
    assert not (client.storage / note_id).exists()
    assert client.get(f"/notes/{note_id}").status_code == 404
    assert client.delete(f"/notes/{note_id}").status_code == 404


def test_ocr_failure_persists_status_and_partial_result(tmp_path, monkeypatch, app_factory):
    settings = Settings(storage_dir=tmp_path)
    app = app_factory(settings)
    recognize = StubOCREngine.recognize

    def fail_second_page(self, data):
        if data != JPEG:
            raise ValueError("Ошибка OCR")
        return recognize(self, data)

    monkeypatch.setattr(StubOCREngine, "recognize", fail_second_page)
    with TestClient(app, raise_server_exceptions=False) as client:
        files = [
            ("files", ("first.jpg", JPEG, "image/jpeg")),
            ("files", ("second.jpg", JPEG + b"invalid", "image/jpeg")),
        ]
        assert client.post("/notes", files=files).status_code == 500
        note_id = client.get("/notes").json()["items"][0]["note_id"]

    with TestClient(app_factory(settings)) as client:
        detail = client.get(f"/notes/{note_id}").json()
        assert detail["status"] == "failed"
        assert [page["index"] for page in detail["pages"]] == [0]
        assert (tmp_path / note_id / "page_001.jpg").exists()


def test_recover_upload_before_and_after_metadata_commit(tmp_path, monkeypatch):
    store = NoteStore(tmp_path)
    legacy = tmp_path / ("a" * 32)
    legacy.mkdir()
    photo = legacy / "page_000.jpg"
    photo.write_bytes(JPEG)
    uncommitted = tmp_path / ".pending-uploads" / ("b" * 32)
    uncommitted.mkdir()
    (uncommitted / "page_000.jpg").write_bytes(JPEG)

    def interrupt_publication(_):
        raise OSError("Не удалось переместить фотографии")

    with monkeypatch.context() as patch:
        patch.setattr(store, "_publish_upload", interrupt_publication)
        with pytest.raises(OSError):
            store.create([(".jpg", JPEG)])

    recovered = NoteStore(tmp_path)
    note, = recovered.list()
    assert note.status.value == "processing"
    assert note.pages == []
    assert (tmp_path / note.note_id / "page_000.jpg").read_bytes() == JPEG
    assert not uncommitted.exists()
    assert recovered.get(legacy.name) is None
    assert photo.read_bytes() == JPEG


def test_recover_partial_delete_without_removing_neighbor(tmp_path, monkeypatch):
    store = NoteStore(tmp_path)
    target = store.create([(".jpg", JPEG), (".jpg", JPEG)])
    neighbor = store.create([(".jpg", JPEG)])
    remove_folder = store._remove_folder

    def interrupt_cleanup(folder):
        if folder == tmp_path / target.note_id:
            (folder / "page_000.jpg").unlink()
            raise PermissionError("Одна из фотографий заблокирована")
        remove_folder(folder)

    with monkeypatch.context() as patch:
        patch.setattr(store, "_remove_folder", interrupt_cleanup)
        with pytest.raises(PermissionError):
            store.delete(target.note_id)
    assert store.get(target.note_id) is None
    assert (tmp_path / target.note_id / "page_001.jpg").exists()

    recovered = NoteStore(tmp_path)
    assert recovered.get(target.note_id) is None
    assert not (tmp_path / target.note_id).exists()
    assert recovered.get(neighbor.note_id) is not None
    assert (tmp_path / neighbor.note_id / "page_000.jpg").read_bytes() == JPEG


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

