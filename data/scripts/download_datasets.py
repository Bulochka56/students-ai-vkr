"""Загрузка открытых наборов рукописного русского текста.

Сначала показывает размер и условия, скачивает только после подтверждения.

Примеры:
    python data/scripts/download_datasets.py --list
    python data/scripts/download_datasets.py --name school_notebooks_ru          # покажет размер и спросит
    python data/scripts/download_datasets.py --name school_notebooks_ru --yes    # без вопроса

Данные кладутся в data/dataset/raw/<name>/ (папка в .gitignore, в git не попадает).
Перед использованием проверьте лицензию на странице набора и сошлитесь на авторов в ВКР.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # папка data/
RAW = ROOT / "dataset" / "raw"

# Наборы, доступные через Hugging Face. Лицензии проверять вручную по ссылке.
DATASETS = {
    "school_notebooks_ru": {
        "repo": "ai-forever/school_notebooks_RU",
        "url": "https://huggingface.co/datasets/ai-forever/school_notebooks_RU",
        "note": "Фото школьных тетрадей, разметка для детекции и OCR. В карточке: MIT.",
    },
}

# Наборы без автоматической загрузки: открыть страницу и скачать вручную.
MANUAL = {
    "hkr": {
        "url": "https://www.github.com/abdoelsayed2016/HKR_Dataset",
        "note": "Только некоммерческие исследования, нужна заявка на доступ.",
    },
}

# Наборы Mendeley Data: загрузка по публичному API без регистрации.
MENDELEY = {
    "school_essays_mendeley": {
        "dataset_id": "vs44v8r3nf",
        "url": "https://data.mendeley.com/datasets/vs44v8r3nf/1",
        "note": "Рукописные школьные сочинения (CC BY-NC 3.0), ~142 МиБ. Текстовая разметка: text.txt на сочинение.",
    },
}

# Наборы Kaggle: нужен аккаунт и токен (~/.kaggle/kaggle.json или KAGGLE_USERNAME/KAGGLE_KEY).
# Скрипт ничего не регистрирует; без токена напишет, что сделать вручную.
KAGGLE = {
    "cyrillic_handwriting": {
        "slug": "constantinwerner/cyrillic-handwriting-dataset",
        "url": "https://www.kaggle.com/datasets/constantinwerner/cyrillic-handwriting-dataset",
        "note": "CC0, ~1,5 ГиБ. В GitHub-репозитории ZackPashkin/Cyrillic-Handwriting-Dataset самих данных нет, только описание.",
    },
}


def human(n: float) -> str:
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} ПБ"


def list_all() -> None:
    print("Автоматическая загрузка:")
    for k, v in DATASETS.items():
        print(f"  {k}: {v['url']}\n      {v['note']}")
    print("\nMendeley Data (без регистрации):")
    for k, v in MENDELEY.items():
        print(f"  {k}: {v['url']}\n      {v['note']}")
    print("\nKaggle (нужен токен):")
    for k, v in KAGGLE.items():
        print(f"  {k}: {v['url']}\n      {v['note']}")
    print("\nСкачать вручную:")
    for k, v in MANUAL.items():
        print(f"  {k}: {v['url']}\n      {v['note']}")


def confirm(args) -> bool:
    if args.yes:
        return True
    if input("Скачать? [y/N] ").strip().lower() not in {"y", "д", "да"}:
        print("Отменено.")
        return False
    return True


def safe_extract(zip_path: Path, dest: Path) -> int:
    """Распаковывает архив, проверяя, что ни один путь не выходит за dest."""
    base = os.path.realpath(dest)
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            if not os.path.realpath(os.path.join(base, info.filename)).startswith(base + os.sep):
                raise RuntimeError(f"Небезопасный путь в архиве: {info.filename!r}")
        z.extractall(base)
        return len(z.infolist())


HEADERS = {"User-Agent": "curl/8"}  # без User-Agent Mendeley отвечает 403


def get_json(url: str, tries: int = 4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:  # у Mendeley API бывают временные 502
            if e.code < 500 or i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


def fetch(url: str, out: Path) -> None:
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=120) as r, open(out, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)


def download_mendeley(name: str, args) -> int:
    info = MENDELEY[name]
    files = get_json(f"https://data.mendeley.com/public-api/datasets/{info['dataset_id']}/files?folder_id=root&version=1")
    total = sum(f["size"] for f in files)
    meta = get_json(f"https://data.mendeley.com/public-api/datasets/{info['dataset_id']}?version=1")
    print(f"Набор: {meta['name']}\nИсточник: {info['url']}")
    print(f"Лицензия: {meta['data_licence']['full_name']}")
    print(f"Файлов: {len(files)}, общий размер: {human(total)}\nКуда: {RAW / name}")
    if not confirm(args):
        return 0
    dl = RAW / name / "_dl"
    dl.mkdir(parents=True, exist_ok=True)
    for f in files:
        out = dl / Path(f["filename"]).name
        fetch(f["content_details"]["download_url"], out)
        h = hashlib.sha256(out.read_bytes()).hexdigest()
        if h != f["content_details"]["sha256_hash"] or out.stat().st_size != f["size"]:
            print("Контрольная сумма или размер не совпали:", out)
            return 1
        n = safe_extract(out, RAW / name / "extracted")
        print(f"{out.name}: сумма совпала, распаковано записей: {n}")
    print("Готово. Дальше: python -I data/scripts/inspect_dataset.py", RAW / name / "extracted")
    return 0


def download_kaggle(name: str, args) -> int:
    info = KAGGLE[name]
    has_token = (Path.home() / ".kaggle" / "kaggle.json").exists() or (
        os.environ.get("KAGGLE_USERNAME") and os.environ.get("KAGGLE_KEY")
    ) or os.environ.get("KAGGLE_API_TOKEN")
    print(f"Набор: {info['slug']}\nИсточник: {info['url']}\n{info['note']}")
    if not has_token:
        print(
            "\nТокена Kaggle нет. Скачать вручную (аккаунт Kaggle бесплатный):\n"
            f"  1) открыть {info['url']} и нажать Download (архив ~1,5 ГиБ);\n"
            f"  2) распаковать в {RAW / name}\n"
            "Либо создать токен (Kaggle -> Settings -> API) и запустить скрипт ещё раз."
        )
        return 2
    try:
        from kaggle.api.kaggle_api_extended import KaggleApi
    except ImportError:
        print("Установите: pip install kaggle")
        return 1
    api = KaggleApi()
    api.authenticate()
    print(f"Куда: {RAW / name}")
    if not confirm(args):
        return 0
    target = RAW / name
    target.mkdir(parents=True, exist_ok=True)
    api.dataset_download_files(info["slug"], path=str(target), unzip=False, quiet=False)
    for z in target.glob("*.zip"):
        n = safe_extract(z, target / "extracted")
        print(f"{z.name}: распаковано записей: {n}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="показать известные наборы")
    ap.add_argument("--name", choices=sorted({*DATASETS, *MENDELEY, *KAGGLE}), help="какой набор скачать")
    ap.add_argument("--yes", action="store_true", help="не спрашивать подтверждение")
    args = ap.parse_args()

    if args.list or not args.name:
        list_all()
        return 0

    if args.name in MENDELEY:
        return download_mendeley(args.name, args)
    if args.name in KAGGLE:
        return download_kaggle(args.name, args)

    try:
        from huggingface_hub import HfApi, snapshot_download
    except ImportError:
        print("Установите зависимости: pip install -r data/requirements.txt")
        return 1

    info = DATASETS[args.name]
    api = HfApi()
    ds = api.dataset_info(info["repo"], files_metadata=True)
    files = ds.siblings or []
    total = sum((f.size or 0) for f in files)
    print(f"Набор: {info['repo']}")
    print(f"Источник: {info['url']}")
    print(f"Файлов: {len(files)}, общий размер: {human(total)}")
    print(f"Лицензия (по карточке): {getattr(ds.card_data, 'license', None) if ds.card_data else 'не указана'}")
    print(f"Куда: {RAW / args.name}")

    if not confirm(args):
        return 0

    target = RAW / args.name
    target.mkdir(parents=True, exist_ok=True)
    snapshot_download(repo_id=info["repo"], repo_type="dataset", local_dir=str(target))
    print("Готово. Дальше: python data/scripts/inspect_dataset.py", target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
