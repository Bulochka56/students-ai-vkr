# Диагностика BM25, backend и OCR

Дата: 2026-12-13. Production-код не изменялся.

## BM25-baseline

Корпус `research_nlp/corpus/*.txt` разбит на 182 перекрывающихся окна по 400 слов с шагом 320. Параметры BM25: `k1=1.5`, `b=0.75`, токенизация в нижнем регистре. Вопросы взяты из `research_nlp/qa/`, всего 60 answerable и 20 unanswerable.

Evidence-hit для answerable-вопросов составил 45/60 (75,0%) для top-1, 54/60 (90,0%) для top-3 и 56/60 (93,3%) для top-5. Для unanswerable-вопросов корректное отсутствие `absent_keywords` составило 20/20, 18/20 и 15/20.

Команда временного воспроизведения была выполнена из `%TEMP%` и не записывала файлы проекта:

```powershell
& (Join-Path $env:TEMP 'students-paddle-cpython311\\python.exe') $env:TEMP\\students_bm25_baseline.py
```

Ограничения: измеряется попадание evidence в текстовый фрагмент, а не качество генерации ответа. Окна пересекаются, вопросы и evidence подготовлены вручную, проверка отказа по ключевым словам не заменяет оценку faithfulness.

## Backend `cs_01`

Реальное изображение прошло через `POST /notes` с кодом 201 и `GET /notes/{id}` с кодом 200. OCR вернул заглушку. Answerable-вопрос «Что такое алгоритм сортировки?» и unanswerable-вопрос «Сколько стоила машина Холлерита?» получили код 200, `answerable=false` и пустой список источников. Цитата для answerable-вопроса в QA — «алгоритм для упорядочивания элементов в списке».

Причина ограничения — текущий `chat()` всегда возвращает отказ, RAG и настоящий OCR ещё не подключены. Следующий шаг — подключить BM25/RAG для `cs_01` и повторить оба HTTP-теста.

## OCR на страницах

На 50 страницах `notebooks_pages` лучшим оказался `trocr_det` с CER 59,2%, WER 82,8% и WER по мешку слов без пунктуации 55,4%. PaddleOCR показал 72,7% и 95,3%. Новый Paddle-прогон не выполнялся.

Команда воспроизведения сохранённых page-результатов:

```powershell
python research_ocr/run_benchmark.py --engine tesseract easyocr trocr trocr_det --dataset notebooks_pages --limit 50 --preprocessing none --split val --no-resume
```

Ограничения: страницы относятся к School notebooks RU, авторских лекционных фотографий пока нет. Предобработка не подбиралась, а `trocr` обучен на Cyrillic Handwriting.
