"""Обучение модели приложения или проверка на отложенных лекциях."""

import argparse
import sys
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits

# Исследовательские скрипты используют импорты из собственного каталога.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research_nlp"))
from run_balanced_classification import CLASSIFIER, TFIDF, WORD, check_catalog, make_folds
from run_tfidf_baseline import SEED, load_documents, score


def fit(documents):
    pipeline = make_pipeline(
        TfidfVectorizer(**TFIDF, **WORD),
        LogisticRegression(**CLASSIFIER, random_state=SEED),
    )
    return pipeline.fit([doc["text"] for doc in documents], [doc["subject_code"] for doc in documents])


def validate(documents, subject_codes):
    classes = {"subject": subject_codes, "topic": sorted({doc["topic_code"] for doc in documents})}
    for index, held_out in enumerate(make_folds(documents, classes, SEED), start=1):
        held_out_ids = {doc["id"] for doc in held_out}
        train = [doc for doc in documents if doc["id"] not in held_out_ids]
        predicted = fit(train).predict([doc["text"] for doc in held_out])
        expected = [doc["subject_code"] for doc in held_out]
        metrics = score(expected, predicted, subject_codes)
        print(
            f"Fold {index}: train={len(train)}, validation={len(held_out)}, "
            f"accuracy={metrics['accuracy']:.6f}, macro-F1={metrics['macro_f1']:.6f}"
        )
        for doc, actual, prediction in zip(held_out, expected, predicted, strict=True):
            print(f"  {doc['id']}: {actual} -> {prediction}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="Путь к артефакту модели, обученной на всём корпусе")
    mode.add_argument("--validate", action="store_true", help="Проверка на трёх отложенных фолдах")
    args = parser.parse_args()

    documents = load_documents()
    check_catalog(documents)
    labels = {doc["subject_code"]: doc["subject"] for doc in documents}
    with threadpool_limits(limits=1):
        if args.validate:
            validate(documents, sorted(labels))
        else:
            pipeline = fit(documents)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            joblib.dump({"pipeline": pipeline, "labels": labels}, args.output)
            print(f"Saved {len(labels)} subjects trained on {len(documents)} lectures to {args.output}")


if __name__ == "__main__":
    main()
