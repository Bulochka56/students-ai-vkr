# HTTP-проверка RAG для `cs_01`

Дата: 2026-12-17. Контракт: `shared/api_spec.md` v0.2.

## Среда и входные данные

- Backend запущен локально через Uvicorn на `http://127.0.0.1:8011`.
- Для изоляции от экземпляра на `8010` использован временный модуль `server.py` в этой папке. Он создаёт то же FastAPI-приложение и подменяет только OCR тестовым адаптером, возвращающим текст `research_nlp/corpus/cs_01.txt`. Production-код и API-контракт не менялись.
- Входной файл `cs_01.jpg` отправлен multipart-полем `files` с MIME `image/jpeg`.

## Команды

```powershell
cd C:\Users\Admin\Desktop\students_ai\backend
.venv\Scripts\python.exe -m uvicorn http_check.server:app --app-dir . --host 127.0.0.1 --port 8011
```

HTTP-запросы выполнены Python/httpx-скриптом с базовым URL `http://127.0.0.1:8011`:

```text
GET /health
POST /notes  files={"files": ("cs_01.jpg", ..., "image/jpeg")}
GET /notes/{note_id}
POST /notes/{note_id}/chat {"question":"Что такое алгоритм сортировки?"}
POST /notes/{note_id}/chat {"question":"Сколько стоила машина Холлерита?"}
GET /notes/unknown-note-id
POST /notes/unknown-note-id/chat {"question":"Что такое алгоритм сортировки?"}
```

Полные JSON-ответы сохранены в [raw_results.json](raw_results.json).

## Фактические ответы

`GET /health` — HTTP **200**:

```json
{"status":"ok","ocr_engine":"test-corpus-cs_01","llm_provider":"stub"}
```

`POST /notes` — HTTP **201**:

```json
{"note_id":"0d750bb5cc504ec6991449c8f8aa3bb4","status":"ready","pages":1}
```

`GET /notes/{note_id}` — HTTP **200**; `status=ready`, `pages=1`, `subject=null`, `topic=null`, `summary=null`. Полный ответ с текстом страницы находится в `raw_results.json`.

Answerable-вопрос — HTTP **200**:

```json
{"answer":"Алгоритм сортировки — это алгоритм для упорядочивания элементов в списке.","sources":[{"page":0,"fragment":"Алгоритм сортировки — это алгоритм для упорядочивания элементов в списке."}],"answerable":true}
```

Unanswerable-вопрос — HTTP **200**:

```json
{"answer":"В тексте выбранного конспекта ответа нет.","sources":[],"answerable":false}
```

Неизвестный `note_id`:

- `GET /notes/unknown-note-id` — HTTP **404**, `{"detail":"Конспект не найден"}`.
- `POST /notes/unknown-note-id/chat` — HTTP **404**, `{"detail":"Конспект не найден"}`.

## Сверка

| Проверка | Ожидание | Факт |
|---|---|---|
| Multipart upload | `files`, HTTP 201 | Выполнено: HTTP 201, `pages=1` |
| Состояние заметки | `ready` | Выполнено: HTTP 200, `status=ready` |
| Answerable-вопрос | HTTP 200, `answerable=true`, непустой ответ | Выполнено |
| Evidence и sources | Непустой `sources` с `page` и `fragment` | Выполнено: `page=0`, fragment содержит определение |
| Unanswerable-вопрос | HTTP 200, `answerable=false`, отказ, `sources=[]` | Выполнено |
| Неизвестный note_id | HTTP 404, JSON `detail` | Выполнено для GET и chat |

Расхождений с `shared/api_spec.md` v0.2 не найдено. Переход `processing` в этом запуске не наблюдался, так как текущая реализация обрабатывает загрузку синхронно. Тестовый OCR-адаптер нужен потому, что штатная `stub` не извлекает текст корпуса; это ограничение тестового стенда.

## Тесты

```powershell
cd C:\Users\Admin\Desktop\students_ai\backend
.venv\Scripts\python.exe -m pytest -q
```

Результат: **14 passed**, одно стандартное `DeprecationWarning` от `starlette.testclient`.
