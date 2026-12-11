"""Конвертер School notebooks RU в общий формат (shared/dataset_format.md).

Что делает:
  * из аннотаций (COCO, слова с group_id = строка) собирает текст страницы:
    слова группируются по group_id, строки идут сверху вниз, слова слева направо;
    берутся категории pupil_text (0), pupil_comment (1), teacher_comment (2);
  * кладёт images/raw/snru_<id>.jpg, transcripts/snru_<id>.txt, metadata.csv, splits.json
    в data/dataset/processed/school_notebooks_ru/.

Пример:
    python3 -I data/scripts/convert_school_notebooks.py            # все выборки
    python3 -I data/scripts/convert_school_notebooks.py --splits test val --limit 20
"""
from __future__ import annotations

import argparse
import csv
import json
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "dataset" / "raw" / "school_notebooks_ru"
OUT = ROOT / "dataset" / "processed" / "school_notebooks_ru"
TEXT_CATS = {0: "pupil_text", 1: "pupil_comment", 2: "teacher_comment"}
COLS = ["page_id", "author_id", "subject", "topic", "lecture_id", "device", "lighting", "paper",
        "pen", "angle_deg", "legibility", "split", "has_formulas", "has_diagrams", "source"]


def bbox(seg):
    pts = seg[0] if seg and isinstance(seg[0], list) else seg
    xs, ys = pts[0::2], pts[1::2]
    return min(xs), min(ys), max(ys)


def page_text(words):
    """words: список (group_id, x, y_top, y_bottom, text) -> текст страницы по строкам.

    Около 3-4 % слов (в основном комментарии на полях) не имеют group_id. Раньше они
    сливались в одну псевдо-строку с перемешанным порядком. Теперь слова без группы
    объединяются в строку, только если их вертикальные интервалы перекрываются больше
    чем наполовину, иначе каждое становится отдельной строкой.
    """
    lines = defaultdict(list)
    loose = []  # [y0, y1, [слова]] для слов без group_id
    for gid, x, y0, y1, t in words:
        if gid is not None:
            lines[("g", gid)].append((x, (y0 + y1) / 2, t))
            continue
        for ln in loose:
            ov = min(y1, ln[1]) - max(y0, ln[0])
            if ov > 0.5 * min(y1 - y0, ln[1] - ln[0]):
                ln[0], ln[1] = min(y0, ln[0]), max(y1, ln[1])
                ln[2].append((x, (y0 + y1) / 2, t))
                break
        else:
            loose.append([y0, y1, [(x, (y0 + y1) / 2, t)]])
    for i, ln in enumerate(loose):
        lines[("u", i)] = ln[2]
    ordered = []
    for ws in lines.values():
        ws.sort()
        ordered.append((sum(w[1] for w in ws) / len(ws), " ".join(w[2] for w in ws)))
    ordered.sort()
    return "\n".join(t for _, t in ordered)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--splits", nargs="+", default=["train", "val", "test"])
    ap.add_argument("--limit", type=int, help="не больше N страниц на выборку (для проверки)")
    ap.add_argument("--no-images", action="store_true", help="не распаковывать картинки")
    args = ap.parse_args()

    (OUT / "images" / "raw").mkdir(parents=True, exist_ok=True)
    (OUT / "transcripts").mkdir(parents=True, exist_ok=True)
    zf = None if args.no_images else zipfile.ZipFile(RAW / "images.zip")
    names = set(zf.namelist()) if zf else set()
    splits, rows, skipped = {"seed": 42}, [], 0

    for split in args.splits:
        ann = json.loads((RAW / f"annotations_{split}.json").read_text(encoding="utf-8"))
        by_img = defaultdict(list)
        for a in ann["annotations"]:
            t = (a.get("attributes") or {}).get("translation")
            if a["category_id"] in TEXT_CATS and t:
                x, y0, y1 = bbox(a["segmentation"])
                by_img[a["image_id"]].append((a.get("group_id"), x, y0, y1, t.strip()))
        ids = []
        for im in ann["images"][: args.limit]:
            text = page_text(by_img.get(im["id"], []))
            src = f"images/{im['file_name']}"
            if not text or (zf and src not in names):
                skipped += 1
                continue
            pid = "snru_" + Path(im["file_name"]).stem
            (OUT / "transcripts" / f"{pid}.txt").write_text(text, encoding="utf-8")
            dst = OUT / "images" / "raw" / f"{pid}.jpg"
            # повторный запуск продолжает с места обрыва; файл другого размера (оборванная
            # запись) перезаписывается
            if zf and (not dst.exists() or dst.stat().st_size != zf.getinfo(src).file_size):
                dst.write_bytes(zf.read(src))
            rows.append({"page_id": pid, "split": split, "source": "school_notebooks_ru",
                         "legibility": "", "has_formulas": "", "has_diagrams": ""})
            ids.append(pid)
        splits[split] = ids
        print(f"{split}: {len(ids)} страниц")

    with open(OUT / "metadata.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLS})
    (OUT / "splits.json").write_text(json.dumps(splits, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Готово: {len(rows)} страниц, пропущено {skipped}. Папка: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
