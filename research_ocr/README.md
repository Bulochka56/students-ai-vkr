# Бенчмарк OCR: CER/WER

Запуск из папки `research_ocr` (Windows, PowerShell). Данные берутся из `../data/dataset`, результаты пишутся в `../results/ocr/`.

## Что считается
| Набор (`--dataset`) | Единица | Эталон |
|---|---|---|
| `notebooks_lines` | строка тетради (обрезка по рамке слов строки, только текст ученика) | слова по `group_id` из COCO-аннотаций |
| `notebooks_pages` | страница | `processed/.../transcripts` (пометки учителя на полях вклиниваются между строками, порядок условен: дополнительно считается `WER_bow_nopunct`, без учёта порядка слов) |
| `essays` | сочинение целиком (страницы склеиваются) | `text.txt`; CER/WER по документу |
| `cyrillic_words` | слово/короткая фраза | `train.tsv`/`test.tsv` |

Метрики: `CER`, `WER` (с пунктуацией), `CER_nopunct`, `WER_nopunct`, `CER_macro` (среднее по образцам), для страниц и сочинений `WER_bow_nopunct`. Остальные метрики микро: сумма правок / сумма длин эталона. Нормализация: нижний регистр, ё=е, пробелы схлопнуты (`bench/metrics.py`).

Разбиения: `val` для экспериментов, `test` только с `--final` (и повторно не считается без `--force`).
- notebooks: официальные val (150 стр.) и test (150 стр.);
- essays: в архиве нет val, поэтому val = 18 сочинений train, test = 71 официальный;
- cyrillic_words: val = 1000 случайных фрагментов train (seed 42), test = официальный `test.tsv`.
`--limit N` берёт детерминированную подвыборку (seed 42).

## Установка (один раз)
```powershell
cd C:\Users\Admin\Desktop\students_ai\research_ocr
python -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install numpy pillow opencv-python rapidfuzz pytesseract
python tests\test_metrics.py                                   # 5 тестов метрик
python run_benchmark.py --engine empty --dataset all --limit 5 # проверка конвейера без моделей (CER=100% это норма)
```
- **Tesseract**: установить сборку UB-Mannheim (https://github.com/UB-Mannheim/tesseract/wiki), при установке отметить язык Russian (или положить `rus.traineddata` в `tessdata`). Путь `C:\Program Files\Tesseract-OCR\tesseract.exe` находится сам; иначе `--tesseract-cmd` или переменная `TESSERACT_CMD`.
- **EasyOCR и TrOCR**: `pip install torch --index-url https://download.pytorch.org/whl/cu124` (проверить актуальную команду на pytorch.org), затем `pip install easyocr transformers sentencepiece`. Веса скачаются при первом запуске.
- **PaddleOCR**: отдельное окружение, чтобы не конфликтовало с torch: `python -m venv .venv-paddle`, там `pip install paddlepaddle paddleocr numpy pillow opencv-python rapidfuzz` (CPU-версии хватает). Поддерживаются API 2.x и 3.x.

## Запуск
```powershell
python run_benchmark.py --list
# быстрый пробный прогон по всем движкам на val
python run_benchmark.py --engine tesseract easyocr trocr --dataset all --limit 50
# PaddleOCR (в своём окружении)
.\.venv-paddle\Scripts\python run_benchmark.py --engine paddleocr --dataset all --limit 50
# полный val, затем предобработка
python run_benchmark.py --engine tesseract easyocr trocr --dataset all
python run_benchmark.py --engine tesseract easyocr trocr --dataset all --preprocessing clahe otsu adaptive deskew
# финал (один раз, на выбранных настройках)
python run_benchmark.py --final --split test --engine tesseract easyocr paddleocr trocr --dataset all --preprocessing none
python run_benchmark.py --summary-only
```
Если движок не запускается, он пропускается с сообщением, остальные идут дальше. Предсказания пишутся в `../results/ocr/predictions/*.jsonl`, прерванный прогон продолжается с места остановки (`--no-resume` начать заново). Подвыборки `--limit 50` для пробы: страницы и сочинения на CPU идут медленно (EasyOCR/Paddle по несколько секунд на страницу).

## Результаты
- `../results/ocr/benchmark.csv`: формат `shared/results_format.md` (`experiment=ocr_<набор>`, `method`=движок, в `notes` версия, железо, с/образец; `n_pages` = число образцов в единицах набора).
- `../results/ocr/benchmark_summary.md`: сводные таблицы для главы 2 (генерируются).

## Известные ограничения
- Скрипт проверен на данных автора только с движком `empty` и метриками (тесты); сами модели в облаке не запускались, возможны мелкие правки API.
- Движок `trocr_det`: TrOCR + детектор слов CRAFT из EasyOCR (слова вырезаются, распознаются и собираются в строки; длинные строки режутся так же). Это основной вариант TrOCR для страниц и сочинений. Движок `trocr` остаётся как «чистый» TrOCR на строках и словах.
- PaddleOCR: страницы уменьшаются до 1280 px по длинной стороне (переменная `PADDLE_MAX_SIDE`), иначе на полноразмерных снимках не хватает ОЗУ.
- TrOCR (`trocr`) распознаёт строки: на страницах строки находятся простой проекцией (`segment_lines`), метод грубый (наклон, тени), поэтому результат TrOCR на страницах и сочинениях занижен относительно его строчного качества. Честная оценка TrOCR: `notebooks_lines`, `cyrillic_words`.
- Модель TrOCR по умолчанию `kazars24/trocr-base-handwritten-ru` (дообучена на Cyrillic Handwriting Dataset). Возможна утечка: тест `cyrillic_words` может пересекаться с обучением модели; в тексте ВКР это оговорить или опираться на `notebooks_lines`/`essays`. Другая модель: `--trocr-model <имя на HuggingFace>`.
- Строки тетрадей вырезаются по прямоугольной рамке слов: у наклонных строк в кадр попадают куски соседних строк.
- Google ML Kit в этот скрипт не входит (мобильный SDK, проверяется руками в Android).
- PaddleOCR на строках/словах запускает и детектор (распознавание без детектора в API 3.x не выделено).
