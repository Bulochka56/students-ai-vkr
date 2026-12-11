# Бэкенд (FastAPI)

Каркас сервера по контракту `../shared/api_spec.md` v0.1. OCR, определение предмета и темы, RAG-чат и выжимка пока заглушки: API уже отвечает в рабочем формате, чтобы поток mobile мог подключаться.

## Запуск (Windows, PowerShell)

Нужен Python 3.11+. Из папки `backend`:

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
```
```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

- Документация и ручная проверка: http://localhost:8000/docs (Swagger, формируется FastAPI автоматически).
- Проверка живости: http://localhost:8000/health
- С телефона в той же сети: добавить `--host 0.0.0.0` и обращаться по IP компьютера. Эмулятор Android видит компьютер как `10.0.2.2`.

Настройки (необязательно): скопировать `.env.example` в `.env`. Переменные: `NOTES_STORAGE_DIR`, `NOTES_MAX_UPLOAD_MB`, `NOTES_MAX_PAGES`, `NOTES_OCR_ENGINE`, `NOTES_LLM_PROVIDER` (stub / gigachat). Ключ GigaChat: `GIGACHAT_CREDENTIALS` и `GIGACHAT_SCOPE` в `.env` (в git не попадает).

## Тесты

```powershell
.venv\Scripts\python -m pytest -q
```

## Эндпоинты

| Метод | Путь | Что делает сейчас |
|---|---|---|
| POST | `/notes` | multipart, поле `files` (одно или несколько фото, по порядку страниц; jpeg/png/heic/webp, до 15 МБ, до 30 страниц). Сохраняет фото в `storage/{note_id}/`, прогоняет заглушку OCR, отвечает `201 {note_id, status, pages}` |
| GET | `/notes/{id}` | `{note_id, status, created_at, text, pages[{index, text, ocr_engine, confidence}], subject, topic, summary}`; `subject`, `topic`, `summary` пока `null` |
| GET | `/notes` | `{items[], total}`; фильтры `subject`, `topic`, поиск `q` (подстрока в тексте) |
| POST | `/notes/{id}/chat` | тело `{question}`; ответ `{answer, sources[{page, fragment}], answerable}`. Заглушка всегда отвечает отказом (`answerable=false`) |
| DELETE | `/notes/{id}` | удаляет конспект и его фото, `204` |
| GET | `/health` | служебный, `{status, ocr_engine}` |

Ошибки: `404` нет конспекта, `413` файл или число страниц больше лимита, `415` не картинка, `422` нет файлов, пустой файл или пустой вопрос.

## Устройство

```
app/
  main.py           create_app(): настройки, хранилище, движок OCR, роутеры
  config.py         настройки из окружения/.env (префикс NOTES_)
  schemas.py        схемы запросов и ответов
  storage.py        фото на диске, метаданные в памяти
  routers/notes.py  эндпоинты /notes
  services/ocr.py   интерфейс OCREngine + StubOCREngine
  services/llm.py   интерфейс LLMProvider + StubLLMProvider + заготовка GigaChatProvider
tests/test_notes.py
```

Подключение настоящего OCR: написать класс с полем `name` и методом `recognize(image: bytes) -> OCRResult`, добавить его в `_ENGINES` в `services/ocr.py`, выставить `NOTES_OCR_ENGINE`.

## Что осталось (известные ограничения каркаса)

- Метаданные конспектов в памяти: после перезапуска список пуст (фото на диске остаются). Следующий шаг: SQLite.
- OCR выполняется синхронно в запросе. С реальной моделью перенести в фоновую задачу: `POST /notes` вернёт `status=processing`, клиент опрашивает `GET /notes/{id}`.
- Нет авторизации и разделения конспектов по пользователям (в контракте «уточнить на этапе реализации»).
- Нет классификатора, RAG и суммаризации. Слой LLM (`services/llm.py`) есть, но `GigaChatProvider` пока без вызова API (проверяет наличие ключа, `complete` бросает NotImplementedError), в эндпоинтах LLM не используется.
- Проверка картинок только по `Content-Type`, без проверки содержимого.

## Вопросы к контракту (нужно согласовать с mobile)

Контракт v0.1 фиксирует пути и формат ответа чата, но не описывает остальные поля. Сам контракт не менял; поля выше это предложение бэкенда для v0.2:
1. Ответы `POST /notes`, `GET /notes/{id}`, `GET /notes`: состав полей (см. таблицу) и поле `status` (`processing` / `ready` / `failed`) под асинхронный OCR.
2. Формат загрузки: multipart, имя поля `files`, лимиты размера и числа страниц.
3. Тело запроса чата `{question}` и формат источника `{page, fragment}`.
4. Пагинация `GET /notes` (пока нет).
