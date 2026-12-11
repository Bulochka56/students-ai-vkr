# Повторный прогон PaddleOCR на `cyrillic_words` (val)

Дата: 2026-12-11. Режим: без предобработки, `limit=50`, `seed=42`, на CPU. PaddleOCR 3.8.0, PaddlePaddle 3.3.1, модели `PP-OCRv5_server_det` и `eslav_PP-OCRv5_mobile_rec` из локального кэша. Сначала выполнена отдельная проба на 5 образцах: 0 ошибок движка. Затем выполнен штатный прогон на 50 образцах: **0 ошибок движка**, CER **85,8%**, WER **100,0%** (без пунктуации: CER 86,8%, WER 100,0%; CER macro 89,3%). Время распознавания в записи бенчмарка — 0,42 с/образец.

При отсутствии базового Python для старого `.venv-paddle` использован официальный переносимый CPython 3.11.9 x64 в `%TEMP%\students-paddle-cpython311`. В его `python311._pth` добавлен абсолютный путь к `research_ocr\.venv-paddle\Lib\site-packages` и строка `import site`. Глобальный Python и старое окружение не менялись. Команда из корня проекта:

```powershell
& (Join-Path $env:TEMP 'students-paddle-cpython311\python.exe') research_ocr/run_benchmark.py --engine paddleocr --dataset cyrillic_words --limit 50 --preprocessing none --split val --no-resume
```

Новый `predictions/cyrillic_words__paddleocr__none__val.jsonl` содержит 50 записей с 50 уникальными ID. Порядок ID и эталоны совпадают с выборкой, которую возвращает `cyrillic_words(..., 'val', 50)`, и с сохранённым JSONL EasyOCR на этой выборке. Метрики независимо пересчитаны из пар `ref`/`hyp` нового JSONL функцией `bench.metrics.score_samples`; значения совпадают с пятью строками PaddleOCR в `benchmark.csv` после округления до 5 знаков. Остальные строки CSV не менялись.

Для этой выборки PaddleOCR выдаёт результат заметно хуже TrOCR, но сравнение с TrOCR на `cyrillic_words` ограничено тем, что используемая модель TrOCR дообучена на этом наборе. Качество OCR на страницах и строках тетрадей оценивается отдельно.
