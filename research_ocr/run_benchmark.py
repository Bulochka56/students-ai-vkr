"""Бенчмарк распознавания рукописного русского текста: CER/WER.

Примеры (из папки research_ocr, Windows PowerShell):
  python run_benchmark.py --list
  python run_benchmark.py --engine empty --dataset cyrillic_words --limit 20          # проверка конвейера
  python run_benchmark.py --engine tesseract easyocr --dataset notebooks_lines cyrillic_words --limit 200
  python run_benchmark.py --engine trocr --dataset all --preprocessing none clahe
  python run_benchmark.py --final --split test --engine tesseract easyocr paddleocr trocr --dataset all   # один раз

Результаты: ../results/ocr/benchmark.csv (формат shared/results_format.md),
предсказания: ../results/ocr/predictions/*.jsonl (прогон можно продолжить), сводка: ../results/ocr/benchmark_summary.md.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import platform
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from bench import metrics  # noqa: E402
from bench.data import DATASETS, SEED  # noqa: E402
from bench.engines import ENGINES  # noqa: E402
from bench.preprocess import PREPROCESSORS  # noqa: E402

COLUMNS = ["experiment", "method", "preprocessing", "split", "metric", "value", "n_pages", "date", "notes"]


def device_note() -> str:
    try:
        import torch
        if torch.cuda.is_available():
            return f"GPU {torch.cuda.get_device_name(0)}"
    except ImportError:
        pass
    return "CPU " + platform.processor()


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def write_summary(res_dir: Path) -> None:
    rows = read_csv(res_dir / "benchmark.csv")
    out = ["# Сводка бенчмарка OCR", "", f"Сгенерировано {dt.date.today()} из benchmark.csv. Значения в процентах.", ""]
    keys = sorted({(r["experiment"], r["split"]) for r in rows})
    for exp, split in keys:
        sub = [r for r in rows if r["experiment"] == exp and r["split"] == split]
        metr = [m for m in ("CER", "CER_nopunct", "WER", "WER_nopunct", "WER_bow_nopunct", "CER_macro")
                if any(r["metric"] == m for r in sub)]
        out += [f"## {exp} / {split}", "", "| метод | предобработка | n | " + " | ".join(metr) + " |",
                "|" + "---|" * (3 + len(metr))]
        combos = sorted({(r["method"], r["preprocessing"]) for r in sub})
        for m, p in combos:
            cells = {r["metric"]: r for r in sub if r["method"] == m and r["preprocessing"] == p}
            n = next(iter(cells.values()))["n_pages"]
            out.append(f"| {m} | {p} | {n} | " + " | ".join(
                f"{float(cells[k]['value']) * 100:.1f}" if k in cells else "" for k in metr) + " |")
        out.append("")
    (res_dir / "benchmark_summary.md").write_text("\n".join(out), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", nargs="+", default=["empty"], help=f"{list(ENGINES)}")
    ap.add_argument("--dataset", nargs="+", default=["cyrillic_words"], help=f"{list(DATASETS)} или all")
    ap.add_argument("--preprocessing", nargs="+", default=["none"], help=f"{list(PREPROCESSORS)}")
    ap.add_argument("--split", default="val", choices=["val", "test"])
    ap.add_argument("--final", action="store_true", help="разрешить test (считать один раз, на финальных настройках)")
    ap.add_argument("--force", action="store_true", help="перезаписать уже посчитанный test")
    ap.add_argument("--limit", type=int, default=None, help="число образцов (детерминированная подвыборка, seed 42)")
    ap.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    ap.add_argument("--tesseract-cmd", default=None)
    ap.add_argument("--trocr-model", default=None)
    ap.add_argument("--data-root", type=Path, default=HERE.parent / "data" / "dataset")
    ap.add_argument("--results-dir", type=Path, default=HERE.parent / "results" / "ocr")
    ap.add_argument("--no-resume", action="store_true")
    ap.add_argument("--summary-only", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()

    if a.list:
        print("Движки:", *ENGINES, "\nНаборы:", *DATASETS, "\nПредобработка:", *PREPROCESSORS)
        return 0
    res = a.results_dir
    if a.summary_only:
        write_summary(res)
        return 0
    if a.split == "test" and not a.final:
        sys.exit("Тест считается один раз на финальных настройках: добавьте --final (см. research_ocr/CLAUDE.md).")
    datasets = list(DATASETS) if a.dataset == ["all"] else a.dataset
    for n, valid in ((a.engine, ENGINES), (datasets, DATASETS), (a.preprocessing, PREPROCESSORS)):
        bad = [x for x in n if x not in valid]
        if bad:
            sys.exit(f"Неизвестно: {bad}. Допустимо: {list(valid)}")

    csv_path = res / "benchmark.csv"
    rows = read_csv(csv_path)
    pred_dir = res / "predictions"
    pred_dir.mkdir(parents=True, exist_ok=True)

    for ename in a.engine:
        try:
            engine = ENGINES[ename](device=a.device, cmd=a.tesseract_cmd, model=a.trocr_model)
        except Exception as ex:  # noqa: BLE001
            print(f"[{ename}] ПРОПУЩЕН: не удалось инициализировать: {ex!r}")
            continue
        for dname in datasets:
            try:
                samples = DATASETS[dname](a.data_root, a.split, a.limit)
            except Exception as ex:  # noqa: BLE001
                print(f"[{dname}] ПРОПУЩЕН: не удалось загрузить: {ex!r}")
                continue
            exp = f"ocr_{dname}"
            for prep in a.preprocessing:
                key = (exp, ename, prep, a.split)
                if a.split == "test" and not a.force and any((r["experiment"], r["method"], r["preprocessing"], r["split"]) == key for r in rows):
                    print(f"[{ename}/{dname}/{prep}] тест уже посчитан, пропуск (--force чтобы перезаписать)")
                    continue
                prep_fn = PREPROCESSORS[prep]
                pfile = pred_dir / f"{dname}__{ename}__{prep}__{a.split}.jsonl"
                done = {}
                if pfile.exists() and not a.no_resume:
                    for ln in pfile.read_text(encoding="utf-8").splitlines():
                        d = json.loads(ln)
                        done[d["id"]] = d
                t0, new = time.time(), 0
                with pfile.open("a" if done else "w", encoding="utf-8") as out:
                    for i, s in enumerate(samples, 1):
                        if s.id in done:
                            continue
                        t1 = time.time()
                        try:
                            parts = [engine.recognize(prep_fn(img), s.mode) for img in s.loader()]
                            hyp, err = "\n".join(parts), None
                        except Exception as ex:  # noqa: BLE001
                            hyp, err = "", repr(ex)
                        d = {"id": s.id, "ref": s.ref, "hyp": hyp, "sec": round(time.time() - t1, 3)}
                        if err:
                            d["error"] = err
                        out.write(json.dumps(d, ensure_ascii=False) + "\n")
                        out.flush()
                        done[s.id] = d
                        new += 1
                        if i % 25 == 0:
                            print(f"  [{ename}/{dname}/{prep}] {i}/{len(samples)}", flush=True)
                recs = [done[s.id] for s in samples if s.id in done]
                errs = sum(1 for d in recs if "error" in d)
                if errs:
                    first = next(d for d in recs if "error" in d)
                    print(f"  !! [{ename}/{dname}/{prep}] ошибок движка: {errs} из {len(recs)}. Первая ({first['id']}): {first['error']}")
                bag = samples[0].unit in ("page", "document") if samples else False
                sc = metrics.score_samples([(d["ref"], d["hyp"]) for d in recs], bag_of_words=bag)
                unit = samples[0].unit if samples else "?"
                note = (f"{engine.info()}; unit={unit}; n_pages=число образцов ({unit}); образцов с ошибкой движка: {errs}; "
                        f"limit={a.limit}; seed={SEED}; {device_note()}; "
                        f"{sum(d['sec'] for d in recs) / max(len(recs), 1):.2f} с/образец; CER/WER микро-среднее")
                rows = [r for r in rows if (r["experiment"], r["method"], r["preprocessing"], r["split"]) != key]
                for m, v in sc.items():
                    rows.append({"experiment": exp, "method": ename, "preprocessing": prep, "split": a.split,
                                 "metric": m, "value": f"{v:.5f}", "n_pages": len(recs),
                                 "date": dt.date.today().isoformat(), "notes": note})
                write_csv(csv_path, rows)
                print(f"[{ename}/{dname}/{prep}/{a.split}] n={len(recs)} (новых {new}, {time.time() - t0:.0f} с) "
                      + " ".join(f"{k}={v * 100:.1f}%" for k, v in sc.items()))
    write_summary(res)
    print("Готово:", csv_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
