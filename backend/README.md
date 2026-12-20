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

## Определение предмета

Из корня репозитория установите зависимости и один раз обучите модель на всех 18 лекциях:

```powershell
$python = '.\backend\.venv\Scripts\python.exe'
& $python -m pip install -r backend/requirements-subject.txt
& $python backend/train_subject_model.py --output backend/storage/subject.joblib
$env:NOTES_SUBJECT_MODEL_PATH=(Resolve-Path backend/storage/subject.joblib).Path
$env:NOTES_STORAGE_DIR=(Resolve-Path backend/storage).Path
$env:NOTES_OCR_ENGINE='paddleocr' # при установленных зависимостях OCR
$env:NOTES_LLM_PROVIDER='stub'
& $python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8010
```

Используйте артефакт, полученный локальным обучением, и одинаковые версии scikit-learn при обучении и запуске. Модель загружается один раз при создании приложения в каждом процессе. После OCR всех страниц классификатор получает объединённый текст. `GET /notes` и `GET /notes/{id}` возвращают русское название предмета из каталога. При пустом тексте, отсутствии или ошибке модели сохраняется результат OCR с `subject=null`. `topic` остаётся `null`.

Для воспроизведения оценки на отложенных лекциях из корня проекта выполните `& $python backend/train_subject_model.py --validate`. На каждом из трёх фолдов векторизатор и классификатор обучаются заново на 12 лекциях и проверяются на остальных шести. Источник метрик для ВКР — [отчёт сбалансированной оценки](../results/nlp/balanced_cv/report.md).

## Чат с локальной моделью

Запустите `llama-server` из [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) с весами [Qwen2.5-1.5B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/main/qwen2.5-1.5b-instruct-q4_k_m.gguf):

```powershell
llama-server.exe --model .\qwen2.5-1.5b-instruct-q4_k_m.gguf --alias qwen2.5-1.5b-instruct --host 127.0.0.1 --port 8080 --ctx-size 8192 --parallel 1 --n-gpu-layers 0
```

В другом терминале из папки `backend`:

```powershell
$env:NOTES_LLM_PROVIDER='llama_cpp'
$env:NOTES_LLAMA_CPP_MODEL='qwen2.5-1.5b-instruct'
$env:NOTES_LLAMA_CPP_PORT='8080'
$env:NOTES_LLAMA_CPP_TIMEOUT_SECONDS='30'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir . --host 127.0.0.1 --port 8011
```

`GET /health` показывает выбранный провайдер. Бэкенд передаёт вопрос и найденный фрагмент только на `127.0.0.1`. Модель выбирает дословную цитату, а сервер проверяет её по фрагменту и сам заполняет `sources`. При отсутствии основания для ответа чат возвращает HTTP 200 с `answerable=false` и пустым `sources`. Если модель дала некорректный ответ или недоступна, чат возвращает HTTP 502 с полем `detail`. При таймауте возвращается HTTP 504 с полем `detail`. Режим `stub` по умолчанию возвращает найденный фрагмент без вызова модели.

## Хранилище

SQLite создаётся в `NOTES_STORAGE_DIR/notes.sqlite3`. При запуске из `backend` с настройками по умолчанию это `backend/storage/notes.sqlite3`. Фотографии хранятся по прежним путям `NOTES_STORAGE_DIR/{note_id}/page_000.jpg` и аналогичным для остальных страниц и форматов.

При запуске сервер завершает публикацию фотографий для зафиксированных загрузок, очищает незарегистрированные файлы из служебного каталога `.pending-uploads` и завершает прерванные удаления. Каталоги прежних загрузок без записи в SQLite остаются на диске. API их не показывает, поскольку метаданные старого хранилища были только в памяти.

Итог OCR сохраняется одной транзакцией. При исключении движка сохраняются статус `failed` и результаты уже распознанных страниц. При остановке процесса до записи результата возможен статус `processing`. OCR автоматически не перезапускается.

## Проверки

```powershell
.venv\Scripts\python -m pytest -q
```

Поля, MIME-типы, ошибки и сценарий `processing` зафиксированы в `../shared/api_spec.md`. `/health` показывает активный `ocr_engine`.
