"""Сводка фиксированной OCR-подвыборки и контроль целостности предсказаний."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from bench.data import notebooks_pages  # noqa: E402
from bench.metrics import score_samples  # noqa: E402

DATA = ROOT / "data" / "dataset"
OUT = ROOT / "results" / "ocr"
N = 5
ENGINES = ("trocr_det", "paddleocr")
PREPS = ("none", "clahe", "otsu", "deskew")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


samples = notebooks_pages(DATA, "val", N)
ids = {s.id for s in samples}
manifest = []
for s in samples:
    image = DATA / "processed" / "school_notebooks_ru" / "images" / "raw" / f"{s.id}.jpg"
    manifest.append({"id": s.id, "image": str(image.relative_to(ROOT)), "reference": s.ref,
                    "reference_sha256": hashlib.sha256(s.ref.encode("utf-8")).hexdigest(),
                    "image_sha256": sha256(image), "split": "val", "seed": 42})
(OUT / "fixed_sample_manifest.jsonl").write_text(
    "\n".join(json.dumps(x, ensure_ascii=False) for x in manifest) + "\n", encoding="utf-8"
)

rows = []
fixed_pred_dir = OUT / "predictions_fixed"
fixed_pred_dir.mkdir(parents=True, exist_ok=True)
for engine in ENGINES:
    for prep in PREPS:
        p = OUT / "predictions" / f"notebooks_pages__{engine}__{prep}__val.jsonl"
        if not p.exists():
            rows.append({"engine": engine, "preprocessing": prep, "status": "not_run"})
            continue
        records = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
        by_id = {r["id"]: r for r in records}
        missing = ids - by_id.keys()
        if missing:
            rows.append({"engine": engine, "preprocessing": prep, "status": "incomplete",
                         "n": len(ids - missing), "missing_ids": ",".join(sorted(missing))})
            continue
        recs = [by_id[s.id] for s in samples]
        (fixed_pred_dir / f"notebooks_pages__{engine}__{prep}__val.jsonl").write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in recs) + "\n", encoding="utf-8"
        )
        scores = score_samples([(r["ref"], r.get("hyp", "")) for r in recs], bag_of_words=True)
        errors = sum("error" in r for r in recs)
        empty = sum(not (r.get("hyp") or "").strip() for r in recs)
        rows.append({"engine": engine, "preprocessing": prep, "status": "ok", "n": len(recs),
                     "CER": scores["CER"], "WER": scores["WER"],
                     "CER_nopunct": scores["CER_nopunct"], "WER_nopunct": scores["WER_nopunct"],
                     "WER_bow_nopunct": scores["WER_bow_nopunct"], "CER_macro": scores["CER_macro"],
                     "engine_errors": errors, "empty_predictions": empty,
                     "mean_sec": sum(float(r.get("sec", 0)) for r in recs) / len(recs)})

fields = sorted({k for r in rows for k in r})
with (OUT / "fixed_comparison.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader(); w.writerows(rows)

ok = [r for r in rows if r.get("status") == "ok"]
best = min(ok, key=lambda r: (r["CER"], r["WER"])) if ok else None
md = ["# Сравнение OCR на фиксированной выборке", "",
      "Выборка: `notebooks_pages/val`, 5 страниц, детерминированно `limit=5`, seed 42; "
      "ID и хэши изображений/эталонов сохранены в `fixed_sample_manifest.jsonl`.", "",
      "Метрики CER/WER микро-средние по страницам; дополнительно указаны ошибки движка, пустые ответы и среднее время.", "",
      "| Движок | Предобработка | n | CER | WER | Ошибки | Пустые | с/стр. | Статус |",
      "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
for r in rows:
    if r.get("status") == "ok":
        md.append(f"| {r['engine']} | {r['preprocessing']} | {r['n']} | {r['CER']*100:.1f}% | {r['WER']*100:.1f}% | {r['engine_errors']} | {r['empty_predictions']} | {r['mean_sec']:.2f} | ok |")
    else:
        md.append(f"| {r['engine']} | {r['preprocessing']} | — | — | — | — | — | — | {r['status']} |")
md += ["", "## Выбранный вариант", ""]
if best:
    md.append(f"Лучший из фактически выполненных вариантов: **{best['engine']} + {best['preprocessing']}** "
              f"(CER {best['CER']*100:.1f}%, WER {best['WER']*100:.1f}%, "
              f"ошибок движка {best['engine_errors']}, пустых ответов {best['empty_predictions']}).")
md += ["", "## Ограничения", "",
       "Авторские лекционные страницы и эталонные расшифровки отсутствуют; использована открытая школьная выборка.",
       "В доступном окружении нет torch/transformers/EasyOCR, поэтому варианты `clahe`, `otsu`, `deskew` для `trocr_det` не запускались; `trocr_det/none` — ранее завершённый baseline на этой выборке.",
       "PaddleOCR выполнен на тех же пяти ID; параметры преобразований зафиксированы в `research_ocr/bench/preprocess.py`.", ""]
(OUT / "fixed_comparison.md").write_text("\n".join(md), encoding="utf-8")
print(OUT / "fixed_comparison.md")
