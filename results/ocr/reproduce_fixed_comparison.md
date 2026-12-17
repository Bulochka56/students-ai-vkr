# Воспроизводимый запуск фиксированного сравнения

```powershell
cd C:\Users\Admin\Desktop\students_ai
$py = "C:\Users\Admin\AppData\Local\Temp\students-paddle-cpython311\python.exe"
& $py research_ocr/run_benchmark.py --engine paddleocr --dataset notebooks_pages --limit 5 --preprocessing none clahe otsu deskew --device cpu --no-resume
& $py research_ocr/summarize_fixed_comparison.py
```

`trocr_det/none` использует ранее сохранённый прогон из `results/ocr/predictions/notebooks_pages__trocr_det__none__val.jsonl`; для повторения вариантов `trocr_det` требуется окружение с `torch`, `transformers`, `easyocr` и моделью `kazars24/trocr-base-handwritten-ru`.
