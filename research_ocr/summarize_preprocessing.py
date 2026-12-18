"""Сводка фиксированного OCR-сравнения по сохранённым prediction JSONL."""
from __future__ import annotations

import csv
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench.metrics import score_samples

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results" / "ocr"
PRED = RES / "predictions"
DATASET = "notebooks_pages"
METHODS = ("trocr_det", "paddleocr")
PREPS = ("none", "clahe", "otsu", "deskew")
OUT = RES / "preprocessing_comparison.csv"


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    rows: list[dict] = []
    id_sets: dict[str, list[str]] = {}
    for method in METHODS:
        for prep in PREPS:
            path = PRED / f"{DATASET}__{method}__{prep}__val.jsonl"
            records = read(path)
            key = f"{method}/{prep}"
            ids = [r["id"] for r in records]
            id_sets[key] = ids
            if len(ids) != len(set(ids)):
                raise SystemExit(f"duplicate ids in {path}")
            score = score_samples([(r.get("ref", ""), r.get("hyp", "")) for r in records], bag_of_words=True)
            errors = sum("error" in r for r in records)
            empty = sum(not (r.get("hyp") or "").strip() for r in records)
            total_sec = sum(float(r.get("sec", 0.0)) for r in records)
            rows.append({
                "dataset": DATASET, "method": method, "preprocessing": prep, "split": "val",
                "n_images": len(records), "CER": f"{score['CER']:.5f}", "WER": f"{score['WER']:.5f}",
                "empty_predictions": empty, "engine_errors": errors,
                "total_seconds": f"{total_sec:.3f}", "mean_seconds": f"{total_sec / len(records):.3f}" if records else "",
                "prediction_file": str(path.relative_to(ROOT)).replace("\\", "/"),
                "date": date.today().isoformat(),
            })
    reference = next(iter(id_sets.values()))
    mismatches = {k: (ids != reference) for k, ids in id_sets.items()}
    if any(mismatches.values()):
        raise SystemExit(f"image id mismatch: {mismatches}")
    fields = list(rows[0])
    with OUT.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader(); writer.writerows(rows)
    (RES / "preprocessing_ids_check.json").write_text(json.dumps({
        "dataset": DATASET, "split": "val", "n_images": len(reference),
        "ids": reference, "all_methods_and_preprocessing_match": True,
        "variants": list(id_sets),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(OUT)
    for row in rows:
        print(row["method"], row["preprocessing"], row["n_images"], row["CER"], row["WER"], row["empty_predictions"], row["engine_errors"], row["mean_seconds"])


if __name__ == "__main__":
    main()
