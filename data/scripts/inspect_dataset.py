"""Быстрый осмотр скачанного набора: типы файлов, размеры, структура разметки.

Нужен, чтобы увидеть формат до написания конвертера в общий формат (shared/dataset_format.md).

Пример:
    python data/scripts/inspect_dataset.py data/dataset/raw/school_notebooks_ru
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

IMG = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}


def human(n: float) -> str:
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} ТБ"


def shape(obj, depth: int = 0, max_depth: int = 3) -> str:
    """Краткое описание структуры JSON."""
    if depth >= max_depth:
        return type(obj).__name__
    if isinstance(obj, dict):
        items = list(obj.items())[:8]
        inner = ", ".join(f"{k}: {shape(v, depth + 1, max_depth)}" for k, v in items)
        more = "..." if len(obj) > 8 else ""
        return "{" + inner + more + "}"
    if isinstance(obj, list):
        return f"list[{len(obj)}] of " + (shape(obj[0], depth + 1, max_depth) if obj else "empty")
    return type(obj).__name__


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path)
    args = ap.parse_args()
    root: Path = args.path
    if not root.exists():
        print("Папка не найдена:", root)
        return 1

    ext, sizes = Counter(), Counter()
    imgs, jsons, parquets, tsvs = [], [], [], []
    for p in root.rglob("*"):
        if not p.is_file() or ".cache" in p.parts:
            continue
        e = p.suffix.lower()
        ext[e] += 1
        sizes[e] += p.stat().st_size
        if e in IMG:
            imgs.append(p)
        elif e == ".json":
            jsons.append(p)
        elif e == ".parquet":
            parquets.append(p)
        elif e in {".tsv", ".csv"}:
            tsvs.append(p)

    print(f"Папка: {root}\nТипы файлов:")
    for e, c in ext.most_common():
        print(f"  {e or '(без расширения)'}: {c} шт., {human(sizes[e])}")

    if imgs:
        try:
            from PIL import Image
            dims = Counter()
            for p in imgs[:50]:
                with Image.open(p) as im:
                    dims[im.size] += 1
            print("\nРазмеры первых изображений (ширина x высота: сколько):")
            for d, c in dims.most_common(5):
                print(f"  {d[0]}x{d[1]}: {c}")
        except Exception as ex:  # noqa: BLE001
            print("Не удалось прочитать изображения:", ex)
        print("Примеры файлов:", *[str(p.relative_to(root)) for p in imgs[:3]], sep="\n  ")

    for p in jsons[:3]:
        print(f"\nJSON: {p.relative_to(root)} ({human(p.stat().st_size)})")
        try:
            with p.open(encoding="utf-8") as f:
                print("  структура:", shape(json.load(f)))
        except Exception as ex:  # noqa: BLE001
            print("  не удалось прочитать:", ex)

    for p in parquets[:2]:
        print(f"\nParquet: {p.relative_to(root)}")
        try:
            import pyarrow.parquet as pq
            pf = pq.ParquetFile(p)
            print("  строк:", pf.metadata.num_rows, "| колонки:", pf.schema_arrow.names)
        except ImportError:
            print("  для просмотра установите pyarrow: pip install pyarrow")

    for p in tsvs[:3]:
        print(f"\nТаблица:{p.relative_to(root)} ({human(p.stat().st_size)})")
        with p.open(encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        print(f"  строк: {len(lines)}; первые строки:")
        for ln in lines[:5]:
            print("   ", ln)
    return 0


if __name__ == "__main__":
    sys.exit(main())
