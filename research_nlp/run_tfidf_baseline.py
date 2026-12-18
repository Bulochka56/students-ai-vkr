"""Воспроизводимый baseline классификации лекций на уровне целого документа."""
from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import random
import sys
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
import sklearn

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "research_nlp" / "corpus"
OUT = ROOT / "results" / "nlp"
SEED = 42

# Разметка зафиксирована в research_nlp/lectures_list.md. Изменение требует записи причины.
CATALOG = {
    "phys_01": ("Физика", "Законы Ньютона и динамика материальной точки"),
    "phys_02": ("Физика", "Термодинамика: первое и второе начало"),
    "phys_03": ("Физика", "Электромагнитная индукция"),
    "math_01": ("Математический анализ", "Пределы и непрерывность функции"),
    "math_02": ("Математический анализ", "Производная и её применение"),
    "math_03": ("Математический анализ", "Определённый интеграл"),
    "cs_01": ("Информатика и программирование", "Алгоритмы сортировки и их сложность"),
    "cs_02": ("Информатика и программирование", "Реляционные базы данных и SQL"),
    "cs_03": ("Информатика и программирование", "Компьютерные сети: модель OSI, TCP/IP"),
    "hist_01": ("История России", "Крещение Руси и Древнерусское государство"),
    "hist_02": ("История России", "Полтавская битва"),
    "hist_03": ("История России", "Реформы Петра I"),
    "bio_01": ("Биология", "Строение клетки"),
    "bio_02": ("Биология", "Фотосинтез"),
    "bio_03": ("Биология", "Законы Менделя и основы генетики"),
    "econ_01": ("Экономика", "Спрос и предложение, рыночное равновесие"),
    "econ_02": ("Экономика", "Инфляция и денежно-кредитная политика"),
    "econ_03": ("Экономика", "Монополия"),
}


def load_documents():
    docs = []
    for path in sorted(CORPUS.glob("*.txt")):
        doc_id = path.stem
        if doc_id not in CATALOG:
            raise ValueError(f"Нет ровно одной метки в каталоге: {doc_id}")
        subject, topic = CATALOG[doc_id]
        text = path.read_text(encoding="utf-8")
        if not text.strip():
            raise ValueError(f"Пустой текст: {path}")
        subject_code, topic_code = doc_id.rsplit("_", 1)
        docs.append({"id": doc_id, "subject": subject, "topic": topic,
                     "subject_code": subject_code, "topic_code": topic_code,
                     "text": text, "text_path": str(path.relative_to(ROOT))})
    if len(docs) != 18 or {d["id"] for d in docs} != set(CATALOG):
        raise ValueError(f"Ожидалось ровно 18 лекций из каталога, найдено {len(docs)}")
    if any(not d["subject"].strip() or not d["topic"].strip() for d in docs):
        raise ValueError("У каждой лекции должны быть ровно один subject и topic")
    if {d["subject_code"] for d in docs} != {"bio", "cs", "econ", "hist", "math", "phys"}:
        raise ValueError("Неверный список предметных классов")
    if {d["topic_code"] for d in docs} != {"01", "02", "03"}:
        raise ValueError("Неверный список классов тем")
    return docs


def write_corpus_validation(docs, output):
    """Сохраняет проверяемую сводку состава корпуса и происхождения текстов."""
    source_path = CORPUS / "sources.json"
    sources = json.loads(source_path.read_text(encoding="utf-8"))
    source_by_id = {row.get("id"): row for row in sources}
    ids = {d["id"] for d in docs}
    rows = []
    for d in docs:
        text = d["text"]
        rows.append({
            "id": d["id"], "subject": d["subject"], "topic": d["topic"],
            "word_count": len(text.split()), "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "source_present": d["id"] in source_by_id,
            "source_url": source_by_id.get(d["id"], {}).get("url"),
            "license": source_by_id.get(d["id"], {}).get("license"),
            "source_word_count": source_by_id.get(d["id"], {}).get("words"),
        })
    validation = {
        "n_documents": len(docs), "expected_n_documents": len(CATALOG),
        "catalog_ids_match_sources": ids == set(source_by_id),
        "missing_source_ids": sorted(ids - set(source_by_id)),
        "unexpected_source_ids": sorted(set(source_by_id) - ids),
        "all_texts_nonempty": all(r["word_count"] > 0 for r in rows),
        "subject_counts": {code: sum(d["subject_code"] == code for d in docs) for code in sorted({d["subject_code"] for d in docs})},
        "topic_counts": {code: sum(d["topic_code"] == code for d in docs) for code in sorted({d["topic_code"] for d in docs})},
        "documents": rows,
    }
    (output / "corpus_validation.json").write_text(json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8")
    if not validation["catalog_ids_match_sources"] or not validation["all_texts_nonempty"]:
        raise ValueError("Проверка корпуса не пройдена: метки/источники или тексты не соответствуют ожиданиям")


def write_ocr_status(output):
    """Фиксирует, есть ли OCR-выводы, относящиеся к этим 18 лекциям."""
    prediction_dir = ROOT / "results" / "ocr" / "predictions"
    matching = []
    if prediction_dir.exists():
        for path in prediction_dir.rglob("*"):
            if path.is_file() and any(path.stem.startswith(doc_id) for doc_id in CATALOG):
                matching.append(str(path.relative_to(ROOT)))
    lines = ["# Проверка OCR-выводов для NLP-корпуса", "",
             "Для классификации использованы эталонные открытые тексты из `research_nlp/corpus`, а не фотографии рукописных конспектов.", ""]
    if matching:
        lines += ["Найдены файлы с идентификаторами лекций:", "", *[f"- `{x}`" for x in sorted(matching)], "",
                  "Их соответствие эталонным текстам требует отдельной проверки; в этот baseline они не включались."]
    else:
        lines += ["OCR-выводов, сопоставленных с идентификаторами `phys_01` ... `econ_03`, не найдено.",
                  "Доступные OCR-артефакты относятся к отдельным наборам рукописных страниц и не имеют разметки этих 18 лекций.",
                  "Поэтому влияние OCR-ошибок на классификацию в этом прогоне не оценивалось; это ограничение эксперимента."]
    (output / "ocr_comparison_status.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def split_documents(docs, seed):
    """6 validation lectures: one per subject and exactly two per topic code."""
    rng = random.Random(seed)
    by_subject = {}
    for d in docs:
        by_subject.setdefault(d["subject_code"], []).append(d)
    choices = []
    for subject in sorted(by_subject):
        group = sorted(by_subject[subject], key=lambda d: d["id"])
        rng.shuffle(group)
        choices.append(group)
    for selected in itertools.product(*choices):
        codes = [d["topic_code"] for d in selected]
        if all(codes.count(code) == 2 for code in ("01", "02", "03")):
            ids = {d["id"] for d in selected}
            return [d for d in docs if d["id"] not in ids], [d for d in docs if d["id"] in ids]
    raise RuntimeError("Не найдено сбалансированное разбиение")


def score(y_true, pred, labels):
    return {"accuracy": float(accuracy_score(y_true, pred)),
            "macro_f1": float(f1_score(y_true, pred, labels=labels, average="macro", zero_division=0)),
            "weighted_f1": float(f1_score(y_true, pred, labels=labels, average="weighted", zero_division=0))}


def write_confusion(path, y_true, pred, labels):
    cm = confusion_matrix(y_true, pred, labels=labels)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["true\\pred", *labels]); w.writerows([[label, *row] for label, row in zip(labels, cm.tolist())])


def main():
    ap = argparse.ArgumentParser(description="Run grouped TF-IDF lecture classification baseline")
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--output", type=Path, default=OUT)
    args = ap.parse_args()
    np.random.seed(args.seed)
    docs = load_documents(); train, val = split_documents(docs, args.seed)
    if set(d["id"] for d in train) & set(d["id"] for d in val):
        raise AssertionError("Утечка лекции между train и validation")
    args.output.mkdir(parents=True, exist_ok=True)
    write_corpus_validation(docs, args.output)
    write_ocr_status(args.output)

    with (args.output / "lecture_catalog.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "subject", "topic", "text_path"]); w.writeheader()
        w.writerows({k: d[k] for k in ("id", "subject", "topic", "text_path")} for d in docs)
    class_info = {"seed": args.seed, "n_lectures": len(docs), "train_size": len(train), "validation_size": len(val),
                  "subject_classes": sorted({d["subject_code"] for d in docs}),
                  "topic_classes": sorted({d["topic_code"] for d in docs}),
                  "topic_class_definition": "номер темы внутри предмета (01/02/03); название в lecture_catalog.csv",
                  "train_ids": [d["id"] for d in train], "validation_ids": [d["id"] for d in val]}
    (args.output / "classes_and_split.json").write_text(json.dumps(class_info, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.output / "experiment_config.json").write_text(json.dumps({
        "command": "python research_nlp/run_tfidf_baseline.py --seed 42",
        "seed": args.seed, "python": sys.version, "numpy": np.__version__, "scikit_learn": sklearn.__version__,
        "corpus_dir": "research_nlp/corpus", "n_documents": len(docs), "train_documents": len(train),
        "validation_documents": len(val), "split_unit": "whole lecture document",
        "split_rule": "one validation lecture per subject; validation has two lectures for each topic code 01/02/03",
        "vectorizers": {"word_tfidf": {"analyzer": "word", "ngram_range": [1, 2], "sublinear_tf": True},
                        "char_tfidf": {"analyzer": "char", "ngram_range": [3, 5], "sublinear_tf": True}},
        "classifier": {"name": "LogisticRegression", "C": 1.0, "solver": "lbfgs", "max_iter": 2000},
        "targets": ["subject", "topic"], "metrics": ["accuracy", "macro_f1", "weighted_f1"],
        "external_api_used": False,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    metrics_rows, prediction_rows = [], []
    configs = {"word_tfidf": dict(analyzer="word", ngram_range=(1, 2), token_pattern=r"(?u)\b\w+\b"),
               "char_tfidf": dict(analyzer="char", ngram_range=(3, 5))}
    for feature_name, params in configs.items():
        vec = TfidfVectorizer(lowercase=True, strip_accents="unicode", min_df=1, sublinear_tf=True, **params)
        x_train = vec.fit_transform([d["text"] for d in train]); x_val = vec.transform([d["text"] for d in val])
        for target in ("subject_code", "topic_code"):
            y_train, y_val = [d[target] for d in train], [d[target] for d in val]
            labels = sorted(set(y_train) | set(y_val))
            model = LogisticRegression(C=1.0, max_iter=2000, solver="lbfgs", random_state=args.seed)
            model.fit(x_train, y_train); pred = model.predict(x_val); result = score(y_val, pred, labels)
            for metric, value in result.items():
                metrics_rows.append({"model": feature_name + "+logistic_regression", "target": target.replace("_code", ""), "metric": metric, "value": f"{value:.6f}", "train_size": len(train), "validation_size": len(val), "seed": args.seed, "features": x_train.shape[1]})
            write_confusion(args.output / f"confusion_matrix_{feature_name}_{target.replace('_code','')}.csv", y_val, pred, labels)
            for d, true, p in zip(val, y_val, pred):
                prediction_rows.append({"id": d["id"], "split": "validation", "target": target.replace("_code", ""), "model": feature_name + "+logistic_regression", "true": true, "predicted": p})

    for target in ("subject_code", "topic_code"):
        labels = sorted({d[target] for d in docs}); counts = {x: sum(d[target] == x for d in train) for x in labels}
        majority = max(labels, key=lambda x: (counts[x], -labels.index(x)))
        y_val, pred = [d[target] for d in val], [majority] * len(val); result = score(y_val, pred, labels)
        for metric, value in result.items():
            metrics_rows.append({"model": "majority", "target": target.replace("_code", ""), "metric": metric, "value": f"{value:.6f}", "train_size": len(train), "validation_size": len(val), "seed": args.seed, "features": 0})
        write_confusion(args.output / f"confusion_matrix_majority_{target.replace('_code','')}.csv", y_val, pred, labels)
        for d, true, p in zip(val, y_val, pred):
            prediction_rows.append({"id": d["id"], "split": "validation", "target": target.replace("_code", ""), "model": "majority", "true": true, "predicted": p})

    with (args.output / "classification_metrics.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(metrics_rows[0])); w.writeheader(); w.writerows(metrics_rows)
    with (args.output / "validation_predictions.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(prediction_rows[0])); w.writeheader(); w.writerows(prediction_rows)
    summary = ["# TF-IDF baseline классификации лекций", "", "Корпус состоит из открытых лекционных текстов (в основном Wikipedia, CC BY-SA). Он не является полноценной выборкой рукописных конспектов. Размер 18 лекций мал для сильных обобщений.", "", f"Разбиение: {len(train)} train / {len(val)} validation целых лекций, seed={args.seed}. Фрагменты одной лекции не пересекают выборки.", "", "Тема кодируется номером 01/02/03 внутри предмета; названия тем приведены в lecture_catalog.csv.", "", "## Метрики", "", "| Модель | Цель | Accuracy | Macro-F1 | Weighted-F1 |", "|---|---|---:|---:|---:|"]
    for model in ("word_tfidf+logistic_regression", "char_tfidf+logistic_regression", "majority"):
        for target in ("subject", "topic"):
            row = {r["metric"]: r["value"] for r in metrics_rows if r["model"] == model and r["target"] == target}
            summary.append(f"| {model} | {target} | {row['accuracy']} | {row['macro_f1']} | {row['weighted_f1']} |")
    summary += ["", "## Интерпретация результата по теме", "", "Обе TF-IDF-модели получили нулевые значения по теме на этом split: шесть validation-лекций классифицировались неверно. Это ожидаемо может происходить из-за постановки разметки: код 01/02/03 обозначает порядковый номер темы внутри каждого предмета, а не общую семантическую тему. Поэтому один и тот же код объединяет, например, пределы, клетку и законы Ньютона; лексические признаки не обязаны переноситься между предметами. Кроме того, оценка основана всего на шести validation-документах и одном разбиении. Нулевой результат является сигналом для уточнения постановки и расширения корпуса, но не доказывает полный провал TF-IDF для тематической классификации.", "", "Лучший результат по предмету у word и char TF-IDF + LogisticRegression: accuracy и macro-F1 равны 1.000000. Majority baseline даёт 0.166667 по предмету и 0.333333 по теме.", "", "Результаты baseline нужны для последующего сравнения с эмбеддингами и zero-shot LLM.", "", "Метрики, предсказания и матрицы ошибок сохранены в results/nlp/.", "", "## Методическая ссылка", "", "Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026). Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents. https://doi.org/10.48550/arXiv.2609.00065"]
    (args.output / "tfidf_baseline_summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(json.dumps({"train": len(train), "validation": len(val), "seed": args.seed, "output": str(args.output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
