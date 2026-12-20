# Проверка FastAPI с PaddleOCR, 20 декабря 2026

## Окружение

Команда `uvicorn` из PATH привязана к `C:\Users\Admin\AppData\Local\Programs\Python\Python311\python.exe`. В этом Python и в исходном окружении `backend\.venv` отсутствовал пакет `paddleocr`. Переносимый `students-fastapi-cpython311` видел зависимости API, а `students-paddle-cpython311` — зависимости OCR.

Сервер проверен в `C:\Users\Admin\Desktop\students_ai\backend\.venv\Scripts\python.exe`. В нём одновременно импортированы FastAPI 0.115.14, Uvicorn 0.35.0, PaddleOCR 3.8.0 и Paddle 3.3.1. Для этого в локальное окружение backend добавлен файл `students_ai_paddleocr.pth` с путём к установленным пакетам OCR. При пересоздании окружения на этом компьютере его можно восстановить из корня проекта:

```powershell
(Resolve-Path research_ocr/.venv-paddle/Lib/site-packages).Path |
    Set-Content -Encoding ASCII backend/.venv/Lib/site-packages/students_ai_paddleocr.pth
```

Обе модели загружены из `C:\Users\Admin\.paddlex\official_models`: детектор `PP-OCRv5_server_det` и распознаватель `eslav_PP-OCRv5_mobile_rec`.

## Запуск для Android

```powershell
Set-Location C:\Users\Admin\Desktop\students_ai
$env:NOTES_OCR_ENGINE='paddleocr'
$env:NOTES_LLM_PROVIDER='stub'
$env:PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK='True'
$env:NOTES_STORAGE_DIR=(Resolve-Path backend/storage).Path
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8010
```

Запуск из корня проекта позволяет использовать настройки окружения без чтения `backend/.env`. Android Emulator: `USE_MOCK=false`, `API_BASE_URL=http://10.0.2.2:8010`.

## HTTP и OCR

Проверен JPEG из валидационной выборки School notebooks RU: `data/dataset/processed/school_notebooks_ru/images/raw/snru_2638.jpg`.

| Запрос | HTTP | Результат |
|---|---:|---|
| GET /health | 200 | `status=ok`, `ocr_engine=paddleocr`, `llm_provider=stub` |
| POST /notes | 201 | Multipart-поле `files`, MIME `image/jpeg`. Ответ уже содержал `status=ready`, `pages=1`, `note_id=cc5ac51faf1244cbb6ba1b4c4df9ff26` |
| GET /notes/cc5ac51faf1244cbb6ba1b4c4df9ff26 | 200 | `ready`, у первой страницы движок `paddleocr`, 1196 символов, `confidence=0.5082260993393984` |

Первые две строки OCR дословно:

```text
сrасто, некоторе учителя выдеяломся среди
gpyux.
```

Проверка подтверждает обработку рукописной страницы через HTTP. Точность по эталонной расшифровке и загрузка из Android-приложения в этой сессии не проверялись.
