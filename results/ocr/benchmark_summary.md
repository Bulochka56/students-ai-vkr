# Сводка бенчмарка OCR

Сгенерировано 2026-12-17 из benchmark.csv. Значения в процентах.

## ocr_cyrillic_words / val

| метод | предобработка | n | CER | CER_nopunct | WER | WER_nopunct | CER_macro |
|---|---|---|---|---|---|---|---|
| easyocr | none | 50 | 104.6 | 100.9 | 143.4 | 134.0 | 106.1 |
| empty | none | 5 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| paddleocr | none | 50 | 85.8 | 86.8 | 100.0 | 100.0 | 89.3 |
| tesseract | none | 50 | 92.6 | 91.5 | 117.0 | 115.1 | 94.7 |
| trocr | none | 50 | 0.6 | 0.3 | 3.8 | 1.9 | 1.0 |
| trocr_det | none | 50 | 0.9 | 0.6 | 5.7 | 3.8 | 1.1 |

## ocr_essays / val

| метод | предобработка | n | CER | CER_nopunct | WER | WER_nopunct | WER_bow_nopunct | CER_macro |
|---|---|---|---|---|---|---|---|---|
| easyocr | none | 10 | 94.3 | 85.2 | 163.7 | 138.8 | 137.8 | 95.7 |
| empty | none | 5 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| paddleocr | none | 10 | 58.8 | 59.0 | 93.0 | 92.5 | 91.2 | 56.2 |
| tesseract | none | 10 | 77.6 | 77.2 | 100.2 | 98.5 | 94.9 | 80.6 |
| trocr | none | 10 | 97.7 | 97.6 | 99.8 | 99.8 | 99.8 | 98.7 |
| trocr_det | none | 10 | 43.4 | 42.0 | 76.4 | 72.7 | 58.7 | 47.2 |

## ocr_notebooks_lines / val

| метод | предобработка | n | CER | CER_nopunct | WER | WER_nopunct | CER_macro |
|---|---|---|---|---|---|---|---|
| easyocr | none | 500 | 88.6 | 86.2 | 114.0 | 105.9 | 90.1 |
| empty | none | 5 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| paddleocr | none | 500 | 77.9 | 79.0 | 104.5 | 104.5 | 79.5 |
| tesseract | none | 500 | 92.6 | 92.2 | 106.9 | 104.7 | 93.5 |
| trocr | none | 500 | 41.4 | 40.5 | 82.3 | 80.5 | 35.9 |
| trocr_det | none | 500 | 41.2 | 39.9 | 78.1 | 70.8 | 38.9 |

## ocr_notebooks_pages / val

| метод | предобработка | n | CER | CER_nopunct | WER | WER_nopunct | WER_bow_nopunct | CER_macro |
|---|---|---|---|---|---|---|---|---|
| easyocr | none | 50 | 87.3 | 84.4 | 114.8 | 108.9 | 107.1 | 87.6 |
| empty | none | 5 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| paddleocr | clahe | 5 | 72.6 | 72.1 | 96.4 | 96.4 | 93.9 | 72.2 |
| paddleocr | deskew | 5 | 70.1 | 70.1 | 95.7 | 95.1 | 92.4 | 69.0 |
| paddleocr | none | 5 | 69.0 | 68.9 | 95.3 | 94.7 | 92.7 | 67.9 |
| paddleocr | otsu | 5 | 74.1 | 73.4 | 96.6 | 96.4 | 93.8 | 75.6 |
| tesseract | none | 50 | 90.0 | 89.8 | 99.6 | 98.7 | 97.2 | 91.2 |
| trocr | none | 50 | 99.2 | 99.2 | 99.9 | 99.9 | 99.9 | 98.7 |
| trocr_det | none | 5 | 57.8 | 56.5 | 82.1 | 78.3 | 48.3 | 56.0 |
