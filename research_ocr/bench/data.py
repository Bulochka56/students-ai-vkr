"""Загрузчики наборов. Каждый образец: id, эталон, ленивая загрузка картинки(ок).

Уровни (unit):
  line     — школьные тетради RU, строки по group_id (обрезка по рамке слов строки)
  page     — школьные тетради RU, страница целиком (processed/ эталон; порядок строк условен)
  document — сочинения Mendeley, склейка страниц, эталон text.txt
  word     — Cyrillic Handwriting, слова и короткие фразы
Разбиения: val — для экспериментов, test — только для финала (run_benchmark.py --final).
"""
from __future__ import annotations

import csv
import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image

SEED = 42


@dataclass
class Sample:
    id: str
    ref: str
    mode: str                      # line | page
    loader: Callable[[], list[np.ndarray]]   # список страниц/кадров RGB
    unit: str = "line"
    meta: dict = field(default_factory=dict)


def _rgb(path: Path, box=None) -> np.ndarray:
    with Image.open(path) as im:
        im = im.convert("RGB")
        if box:
            im = im.crop(box)
        return np.asarray(im)


def _pick(items: list, limit: int | None, seed: int = SEED) -> list:
    """Детерминированная подвыборка (seed 42), порядок сохраняется."""
    if limit and limit < len(items):
        idx = sorted(random.Random(seed).sample(range(len(items)), limit))
        return [items[i] for i in idx]
    return items


# ---------- School notebooks RU ----------
def _nb_paths(root: Path):
    return root / "raw" / "school_notebooks_ru", root / "processed" / "school_notebooks_ru"


def notebooks_pages(root: Path, split: str, limit: int | None) -> list[Sample]:
    _, proc = _nb_paths(root)
    ids = json.loads((proc / "splits.json").read_text(encoding="utf-8"))[split]
    ids = _pick(ids, limit)
    return [Sample(pid, (proc / "transcripts" / f"{pid}.txt").read_text(encoding="utf-8"), "page",
                   (lambda p=proc / "images" / "raw" / f"{pid}.jpg": [_rgb(p)]), unit="page")
            for pid in ids]


def notebooks_lines(root: Path, split: str, limit: int | None, pad: int = 6) -> list[Sample]:
    raw, proc = _nb_paths(root)
    ann = json.loads((raw / f"annotations_{split}.json").read_text(encoding="utf-8"))
    names = {im["id"]: im["file_name"] for im in ann["images"]}
    groups: dict[tuple, list] = {}
    for a in ann["annotations"]:
        t = (a.get("attributes") or {}).get("translation")
        if a["category_id"] != 0 or a.get("group_id") is None or not t or not t.strip():
            continue  # только текст ученика, слова привязанные к строке
        pts = np.array(a["segmentation"][0], dtype=float).reshape(-1, 2)
        groups.setdefault((a["image_id"], a["group_id"]), []).append((pts[:, 0].min(), pts, t.strip()))
    samples = []
    for (img_id, gid), words in sorted(groups.items()):
        words.sort(key=lambda w: w[0])
        allp = np.vstack([w[1] for w in words])
        stem = "snru_" + Path(names[img_id]).stem
        path = proc / "images" / "raw" / f"{stem}.jpg"
        box = (int(allp[:, 0].min()) - pad, int(allp[:, 1].min()) - pad,
               int(allp[:, 0].max()) + pad, int(allp[:, 1].max()) + pad)
        samples.append(Sample(f"{stem}_g{gid}", " ".join(w[2] for w in words), "line",
                              (lambda p=path, b=box: [_rgb(p, (max(b[0], 0), max(b[1], 0), b[2], b[3]))]),
                              unit="line"))
    return _pick(samples, limit)


# ---------- Сочинения Mendeley ----------
def essays(root: Path, split: str, limit: int | None) -> list[Sample]:
    """В архиве только train (18) и test (71). val = train (для отладки), test = официальный test."""
    base = root / "raw" / "school_essays_mendeley" / "extracted" / ("test" if split == "test" else "train")
    dirs = sorted((d for d in base.iterdir() if d.is_dir()), key=lambda d: int(d.name))
    out = []
    for d in _pick(dirs, limit):
        pages = sorted(d.glob("*.png"), key=lambda p: int(p.stem))
        out.append(Sample(f"essay_{split}_{d.name}", (d / "text.txt").read_text(encoding="utf-8"), "page",
                          (lambda ps=pages: [_rgb(p) for p in ps]), unit="document",
                          meta={"n_pages": len(pages)}))
    return out


# ---------- Cyrillic Handwriting ----------
def cyrillic_words(root: Path, split: str, limit: int | None) -> list[Sample]:
    """val = случайные 1000 фрагментов из train (seed 42), test = официальный test.tsv."""
    base = root / "raw" / "cyrillic_handwriting"
    folder, tsv = ("test", "test.tsv") if split == "test" else ("train", "train.tsv")
    rows = []
    with (base / tsv).open(encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t", 1)
            if len(parts) == 2 and parts[1].strip():
                rows.append(parts)
    if split == "val":
        rows = random.Random(SEED).sample(rows, min(1000, len(rows)))
    return [Sample(Path(n).stem, t, "line", (lambda p=base / folder / n: [_rgb(p)]), unit="word")
            for n, t in _pick(rows, limit)]


DATASETS = {
    "notebooks_lines": notebooks_lines,
    "notebooks_pages": notebooks_pages,
    "essays": essays,
    "cyrillic_words": cyrillic_words,
}
