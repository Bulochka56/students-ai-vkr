# OCR: сравнение предобработки на полной общей val-выборке

## Дизайн и состояние

Сравнение выполнено на полной общей выборке `notebooks_pages/val`: 50 страниц, `limit=50`, `seed=42`. Все восемь комбинаций используют один и тот же набор и порядок идентификаторов. Проверка сохранена в `preprocessing_ids_check.json`; `test` не использовался.

Считались `trocr_det` и PaddleOCR для исходного изображения (`none`), CLAHE (`clahe`), бинаризации Otsu (`otsu`) и выравнивания наклона (`deskew`). Всего выполнено 400 инференсов: по 200 на каждый движок (4 варианта × 50 страниц). Исходные предсказания и время по страницам сохранены в `predictions/`, итоговая машинная сводка — `preprocessing_comparison.csv`.

## Итоговая таблица

CER и WER — микро-средние по символам и словам после нормализации из `bench/metrics.py`; время — среднее на страницу. Пустой ответ — `hyp`, состоящий только из пробелов; ошибка движка — наличие поля `error`.

| Движок | Предобработка | n | CER | WER | Пустые | Ошибки | с/стр. |
|---|---|---:|---:|---:|---:|---:|---:|
| trocr_det | none | 50 | **59,21%** | **82,79%** | 0 | 0 | 19,398 |
| trocr_det | clahe | 50 | 60,26% | 83,71% | 0 | 0 | 19,419 |
| trocr_det | otsu | 50 | 64,01% | 87,50% | 0 | 0 | 17,019 |
| trocr_det | deskew | 50 | 60,69% | 83,90% | 0 | 0 | 19,134 |
| paddleocr | none | 50 | **72,69%** | **95,28%** | 0 | 0 | 20,631 |
| paddleocr | clahe | 50 | 73,71% | 95,65% | 0 | 0 | 20,937 |
| paddleocr | otsu | 50 | 73,78% | 95,61% | 1 | 0 | 19,306 |
| paddleocr | deskew | 50 | 73,59% | 95,48% | 0 | 0 | 18,816 |

## Вывод для главы 2

На полной общей val-выборке `trocr_det` лучше PaddleOCR по CER и WER при всех четырёх вариантах предобработки. Для обоих движков лучший результат дал исходный вариант `none`: у `trocr_det` CER 59,21% и WER 82,79%, у PaddleOCR — 72,69% и 95,28%. CLAHE, Otsu и deskew не улучшили ни один из этих baseline-результатов. Otsu для PaddleOCR дополнительно дал один пустой ответ.

Статистически или практически обоснованный универсальный победитель предобработки **не определяется**: на 50 страницах исходное изображение стабильно лучше каждого преобразования, поэтому выбирать deskew или контрастирование для приложения по этим данным оснований нет. Практическая рекомендация для текущего прототипа — `none`; влияние более сложной предобработки следует проверять отдельно после появления авторских лекционных страниц.

## Воспроизводимость

Команды из корня проекта:

```powershell
# полный val для TrOCR; 50 страниц, test не используется
research_ocr/.venv/python.exe research_ocr/run_benchmark.py `
  --engine trocr_det --dataset notebooks_pages --limit 50 `
  --preprocessing none clahe otsu deskew --split val --no-resume

# полный val для PaddleOCR через переносимый Python и сохранённое окружение
$env:PYTHONPATH="$(Resolve-Path research_ocr/.venv-paddle/Lib/site-packages);$(Resolve-Path research_ocr)"
C:\Users\Admin\AppData\Local\Temp\students-paddle-cpython311\python.exe `
  research_ocr/run_benchmark.py --engine paddleocr --dataset notebooks_pages `
  --limit 50 --preprocessing none clahe otsu deskew --split val --no-resume

# сводка, пустые ответы, ошибки и проверка одинаковых ID
research_ocr/.venv/python.exe research_ocr/summarize_preprocessing.py

# тесты benchmark-кода
research_ocr/.venv/python.exe -m unittest discover -s research_ocr/tests -v
```

Версии: Python 3.11.9; TrOCR `kazars24/trocr-base-handwritten-ru`; `torch 2.15.0+cu132`, `transformers 5.26.0`, `easyocr 1.7.2`, OpenCV 5.1.0; PaddleOCR 3.8.0, PaddlePaddle 3.3.1, OpenCV 4.10.0, NumPy 2.3.5. TrOCR работал на NVIDIA GeForce RTX 4060; PaddleOCR — в переносимом CPU-окружении.

## Ограничения

- выборка состоит из School notebooks RU, а не из авторских лекционных конспектов;
- `trocr_det` использует CRAFT-сегментацию EasyOCR и TrOCR `kazars24/trocr-base-handwritten-ru`, PaddleOCR — собственные детектор и распознаватель;
- авторские 10–15 страниц с эталонной разметкой ещё не подключены;
- вывод о предобработке относится к этой val-выборке и не заменяет проверку на целевых лекционных материалах.
