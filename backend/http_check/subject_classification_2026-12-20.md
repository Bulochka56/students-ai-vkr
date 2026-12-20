# Проверка классификации предмета, 20 декабря 2026

В рабочем дереве уже были изменения задачи 6. SQLite-хранилище сохраняет `subject` и результаты OCR в одной транзакции. Новая модель получает текст всех страниц в их исходном порядке. API отдаёт русское название предмета. Для пустого текста или недоступной модели возвращается `subject=null` с результатом OCR. `topic=null`, поскольку коды `01–03` имеют смысл только внутри каждого предмета.

## Обучение и запуск

Из корня проекта:

```powershell
$python = '.\backend\.venv\Scripts\python.exe'
& $python -m pip install -r backend/requirements-subject.txt
& $python backend/train_subject_model.py --validate
& $python backend/train_subject_model.py --output backend/storage/subject.joblib
$env:NOTES_SUBJECT_MODEL_PATH=(Resolve-Path backend/storage/subject.joblib).Path
$env:NOTES_STORAGE_DIR='backend/storage/subject-check-real-8011'
$env:NOTES_OCR_ENGINE='paddleocr'
$env:NOTES_LLM_PROVIDER='stub'
$env:PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK='True'
& $python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8011
```

PaddleOCR установлен по инструкции [локального прогона](paddleocr_2026-12-20.md). На этом ПК использованы переносимый Python 3.11.9, scikit-learn 1.9.1, NumPy 2.3.5, SciPy 1.17.1 и joblib 1.6.0. Для обучения использовано существующее окружение `students-paddle-cpython311`. Для прогона FastAPI каталог пакетов этого окружения добавлен в конец `sys.path` процесса, запущенного через `backend/.venv`.

## Отложенные лекции

`--validate` воспроизвёл сбалансированное разбиение с seed 42. На каждом фолде новый словесный TF-IDF и LogisticRegression обучались на 12 лекциях и проверялись на шести отложенных. Использованы подготовка текста, параметры векторизатора и классификатора из [сбалансированной NLP-оценки](../../results/nlp/balanced_cv/report.md).

| Фолд | Верно | Accuracy | Macro-F1 |
|---|---:|---:|---:|
| 1 | 6/6 | 1,0000 | 1,0000 |
| 2 | 6/6 | 1,0000 | 1,0000 |
| 3 | 6/6 | 1,0000 | 1,0000 |

В ВКР приводятся результаты на этих 18 отложенных открытых текстах. Они характеризуют данный корпус. Для приложения отдельно обучен артефакт на всех 18 лекциях.

## HTTP

| Проверка | POST /notes | GET /notes/{id} | GET /notes |
|---|---|---|---|
| Две страницы, OCR-заглушка возвращает текст `cs_01` на каждой странице | 201, `ready` | 200, «Информатика и программирование», `topic=null` | 200, тот же предмет и две страницы |
| `snru_2638.jpg`, PaddleOCR 3.8.0 (PP-OCRv5) | 201, `ready` | 200, «Математический анализ», `topic=null`, 1196 символов, confidence 0,5082 | 200, тот же предмет и одна страница |

Заглушка проверяет интеграцию с известным текстом. JPEG — школьная рукописная страница без эталонной метки из классификатора лекций. Этот прогон проверяет запись и передачу результата, а качество на OCR-текстах следует измерять на размеченных конспектах.

Выдержка из `GET /notes/3205262a919244ac9c514d3839ef20a6` для заглушки:

```json
{
  "note_id": "3205262a919244ac9c514d3839ef20a6",
  "status": "ready",
  "subject": "Информатика и программирование",
  "topic": null
}
```

Ответ `GET /notes?subject=Математический анализ` для PaddleOCR:

```json
{
  "items": [
    {
      "note_id": "707bcd03d8d044d3a480410d3eb2cc91",
      "status": "ready",
      "subject": "Математический анализ",
      "topic": null,
      "created_at": "2026-12-20T09:19:14.898978Z",
      "pages": 1
    }
  ],
  "total": 1
}
```

## Android

Из `mobile` собран и установлен debug APK для Android API 37 (x86_64):

```powershell
flutter build apk --debug --no-pub --target-platform android-x64 --dart-define=USE_MOCK=false --dart-define=API_BASE_URL=http://10.0.2.2:8011
```

В библиотеке и карточке конспекта `707bcd03d8d044d3a480410d3eb2cc91` показано «Математический анализ». В карточке также видны статус `ready`, одна страница и распознанный текст. Сервер подтвердил HTTP 200 для обоих GET-запросов приложения. JPEG для этого прогона загружен прямым HTTP-запросом, библиотека и карточка проверены на Android-эмуляторе.

[Библиотека](C:/Users/Admin/.codex/visualizations/2026/12/20/01a292ba-de46-7650-9ed2-661dd56fa854/subject-library.png) · [Карточка](C:/Users/Admin/.codex/visualizations/2026/12/20/01a292ba-de46-7650-9ed2-661dd56fa854/subject-detail.png)

## Автоматические тесты

- Из `backend` команда `.\.venv\Scripts\python.exe -m pytest -q` дала 20 успешных тестов и одно предупреждение Starlette. Проверены единый вызов модели с текстом двух страниц, пустой текст, ошибки загрузки и предсказания, сохранение и чтение предмета после повторного открытия SQLite.
- Из `mobile` команда `flutter test --no-pub` дала 4 успешных теста.
