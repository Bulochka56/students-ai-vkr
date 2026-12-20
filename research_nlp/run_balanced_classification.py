"""Compare the local lecture classifiers on three balanced validation folds."""

import argparse
import csv
import json
import os
import platform
import random
from collections import Counter
from itertools import product
from pathlib import Path
from statistics import mean, stdev

import numpy
import scipy
import sklearn
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

from run_tfidf_baseline import OUT, ROOT, SEED, load_documents, score


EXPERIMENT = "balanced_lecture_classification"
WORD = {"analyzer": "word", "ngram_range": (1, 2), "token_pattern": r"(?u)\b\w+\b"}
VECTORIZERS = {
    "word_tfidf": WORD,
    "char_tfidf": {"analyzer": "char", "ngram_range": (3, 5)},
    "lsa_embedding": WORD,
}
TFIDF = {"lowercase": True, "strip_accents": "unicode", "min_df": 1, "sublinear_tf": True}
CLASSIFIER = {"C": 1.0, "max_iter": 2000, "solver": "lbfgs"}
METRICS = ("accuracy", "macro_f1")
TARGETS = ("subject", "topic")


def check_catalog(docs):
    with (OUT / "lecture_catalog.csv").open(encoding="utf-8", newline="") as handle:
        catalog = list(csv.DictReader(handle))
    fields = ("id", "subject", "topic", "text_path")
    saved = [(row["id"], row["subject"], row["topic"], Path(row["text_path"]).as_posix()) for row in catalog]
    current = [tuple(d[field] for field in fields[:-1]) + (Path(d["text_path"]).as_posix(),) for d in docs]
    if sorted(saved) != sorted(current):
        raise ValueError("The saved lecture catalog differs from the corpus labels or text paths")


def make_folds(docs, classes, seed):
    subjects, topics = classes["subject"].copy(), classes["topic"].copy()
    cells = Counter((doc["subject_code"], doc["topic_code"]) for doc in docs)
    if len(subjects) != 6 or topics != ["01", "02", "03"] or cells != Counter(product(subjects, topics)):
        raise ValueError("Expected a complete 6 x 3 catalog with one lecture per subject/topic pair")

    rng = random.Random(seed)
    rng.shuffle(subjects)
    rng.shuffle(topics)
    assigned = {
        (subject, topic): (topic_index - subject_index) % 3
        for subject_index, subject in enumerate(subjects)
        for topic_index, topic in enumerate(topics)
    }
    folds = [
        [doc for doc in docs if assigned[(doc["subject_code"], doc["topic_code"])] == index]
        for index in range(3)
    ]
    return folds


def fit_features(train, validation, method, seed):
    vectorizer = TfidfVectorizer(**TFIDF, **VECTORIZERS[method])
    x_train = vectorizer.fit_transform([d["text"] for d in train])
    x_val = vectorizer.transform([d["text"] for d in validation])
    if method == "lsa_embedding":
        n_components = max(1, min(100, x_train.shape[0] - 1, x_train.shape[1] - 1))
        svd = TruncatedSVD(n_components=n_components, random_state=seed)
        x_train = normalize(svd.fit_transform(x_train))
        x_val = normalize(svd.transform(x_val))
    return x_train, x_val


def evaluate_fold(train, validation, classes, seed):
    predictions = {}
    for method in VECTORIZERS:
        x_train, x_val = fit_features(train, validation, method, seed)
        for target in TARGETS:
            y_train = [d[f"{target}_code"] for d in train]
            model = LogisticRegression(**CLASSIFIER, random_state=seed)
            model.fit(x_train, y_train)
            predictions[(method + "+logistic_regression", target)] = model.predict(x_val)

    for target in TARGETS:
        counts = Counter(d[f"{target}_code"] for d in train)
        majority = max(classes[target], key=counts.__getitem__)
        predictions[("majority", target)] = [majority] * len(validation)
    return predictions


def write_csv(path, rows, fieldnames):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--date", required=True, help="Recorded run date (YYYY-MM-DD)")
    parser.add_argument("--output", type=Path, default=OUT / "balanced_cv")
    args = parser.parse_args()

    docs = load_documents()
    check_catalog(docs)
    classes = {target: sorted({d[f"{target}_code"] for d in docs}) for target in TARGETS}
    folds = make_folds(docs, classes, args.seed)
    config = {
        "experiment": EXPERIMENT,
        "date": args.date,
        "seed": args.seed,
        "split_rule": "Shuffle sorted subjects then sorted topics with one random.Random(seed). "
        "Zero-based fold index = (topic_index - subject_index) % 3 in the shuffled orders.",
        "classes": classes,
        "catalog": (OUT / "lecture_catalog.csv").relative_to(ROOT).as_posix(),
        "classifier": {"name": "LogisticRegression", **CLASSIFIER, "random_state": args.seed},
        "tfidf": {method: {**TFIDF, **params} for method, params in VECTORIZERS.items()},
        "lsa": {"name": "TruncatedSVD", "n_components": "max(1, min(100, n_train - 1, n_features - 1))",
                "random_state": args.seed, "normalization": "L2"},
        "majority_tie_break": "lexicographically smallest code among the most frequent train classes",
        "versions": {"python": platform.python_version(), "numpy": numpy.__version__,
                     "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
        "hardware": {"device": "CPU", "processor": os.environ.get("PROCESSOR_IDENTIFIER") or platform.processor(),
                     "compute_threads": 1},
        "external_api_used": False,
        "folds": [],
    }
    metric_rows, prediction_rows = [], []
    fold_scores = {}
    notes = (f"seed={args.seed}, scikit-learn {sklearn.__version__}, CPU (1 thread), "
             "parameters in folds.json, unit=whole lecture, n_pages not applicable")
    with threadpool_limits(limits=1):
        for index, validation in enumerate(folds, start=1):
            fold = f"fold_{index}"
            val_ids = [d["id"] for d in validation]
            train = [d for d in docs if d["id"] not in val_ids]
            config["folds"].append({
                "fold": fold, "train_ids": [d["id"] for d in train], "validation_ids": val_ids,
            })
            for (method, target), predicted in evaluate_fold(train, validation, classes, args.seed).items():
                true = [d[f"{target}_code"] for d in validation]
                scores = score(true, predicted, classes[target])
                for metric in METRICS:
                    value = scores[metric]
                    fold_scores.setdefault((method, target, metric), []).append(value)
                    metric_rows.append({
                        "experiment": EXPERIMENT, "method": method, "preprocessing": "none",
                        "split": fold, "metric": metric, "value": f"{value:.6f}", "n_pages": "",
                        "date": args.date, "notes": notes, "target": target,
                        "n_train_lectures": len(train), "n_validation_lectures": len(validation), "seed": args.seed,
                    })
                for lecture_id, actual, pred in zip(val_ids, true, predicted, strict=True):
                    prediction_rows.append({
                        "fold": fold, "id": lecture_id, "method": method, "target": target,
                        "true": actual, "predicted": pred,
                    })

    summary_rows = [
        {"method": method, "target": target, "metric": metric, "n_folds": len(values),
         "mean": f"{mean(values):.6f}", "sample_std": f"{stdev(values):.6f}",
         "min": f"{min(values):.6f}", "max": f"{max(values):.6f}"}
        for (method, target, metric), values in fold_scores.items()
    ]
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "folds.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(args.output / "fold_metrics.csv", metric_rows, metric_rows[0])
    write_csv(args.output / "aggregate_metrics.csv", summary_rows, summary_rows[0])
    write_csv(args.output / "predictions.csv", prediction_rows, prediction_rows[0])
    errors = [row for row in prediction_rows if row["true"] != row["predicted"]]
    write_csv(args.output / "errors.csv", errors, prediction_rows[0])


if __name__ == "__main__":
    main()
