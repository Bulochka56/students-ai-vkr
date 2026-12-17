# Бэкенд (FastAPI)

Сервер принимает фотографии через `POST /notes`, распознаёт их выбранным движком OCR и отдаёт результат через `GET /notes/{id}`. Контракт v0.2 описан в `../shared/api_spec.md`.

## Запуск

Нужен Python 3.11+. Из папки `backend`:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --app-dir . --reload --port 8000
```

Для настоящего OCR дополнительно установите `requirements-ocr.txt` и задайте `NOTES_OCR_ENGINE=paddleocr`:

```powershell
.venv\Scripts\python -m pip install -r requirements-ocr.txt
$env:NOTES_OCR_ENGINE='paddleocr'
.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Если переменная не задана, используется `stub`, что сохраняет локальный запуск без тяжёлых моделей. Android-эмулятор обращается к компьютеру по `http://10.0.2.2:8000`.

## Проверки

```powershell
.venv\Scripts\python -m pytest -q
```

Поля, MIME-типы, ошибки и сценарий `processing` зафиксированы в `../shared/api_spec.md`. `/health` показывает активный `ocr_engine`.
