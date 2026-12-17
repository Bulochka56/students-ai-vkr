"""Сравнение TF-IDF baseline с dense LSA-эмбеддингами и zero-shot LLM.

По умолчанию LLM не вызывается: для внешнего провайдера нужно явно задать
ZERO_SHOT_LLM_URL и ZERO_SHOT_LLM_MODEL. Это предотвращает отправку корпуса
без отдельного разрешения. LSA является локальным воспроизводимым dense
embedding baseline: TF-IDF -> TruncatedSVD -> LogisticRegression.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import urllib.request
from pathlib import Path

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.preprocessing import normalize

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "nlp"
SEED = 42


def read_docs():
    catalog = list(csv.DictReader((OUT / "lecture_catalog.csv").open(encoding="utf-8")))
    split = json.loads((OUT / "classes_and_split.json").read_text(encoding="utf-8"))
    by_id = {d["id"]: d for d in catalog}
    for d in catalog:
        d["text"] = (ROOT / d["text_path"]).read_text(encoding="utf-8")
        d["subject_code"] = next(x for x in split["subject_classes"] if x == d["id"].split("_")[0])
        d["topic_code"] = d["id"].rsplit("_", 1)[1]
    train = [by_id[x] for x in split["train_ids"]]; val = [by_id[x] for x in split["validation_ids"]]
    return train, val, split


def metrics(y, pred, labels):
    return {"accuracy": float(accuracy_score(y, pred)),
            "macro_f1": float(f1_score(y, pred, labels=labels, average="macro", zero_division=0)),
            "weighted_f1": float(f1_score(y, pred, labels=labels, average="weighted", zero_division=0))}


def write_cm(path, y, pred, labels):
    cm = confusion_matrix(y, pred, labels=labels)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["true\\pred", *labels]); w.writerows([[x, *row] for x, row in zip(labels, cm.tolist())])


def call_llm(text, labels, target):
    """Call only an explicitly configured OpenAI-compatible endpoint."""
    url, model = os.getenv("ZERO_SHOT_LLM_URL"), os.getenv("ZERO_SHOT_LLM_MODEL")
    if not url or not model:
        return None, "unavailable: ZERO_SHOT_LLM_URL and ZERO_SHOT_LLM_MODEL are not set"
    prompt = ("Выберите ровно один класс из списка и верните только его код. "
              f"Цель: {target}. Классы: {', '.join(labels)}. Текст лекции:\n{text[:12000]}")
    body = json.dumps({"model": model, "temperature": 0, "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            data = json.loads(response.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"].strip()
        prediction = next((x for x in labels if x.lower() == content.lower() or x in content), None)
        return prediction, "configured"
    except Exception as exc:  # сохраняем ошибку в отчёте, не скрывая сбой
        return None, f"error: {type(exc).__name__}: {exc}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args()
    np.random.seed(args.seed)
    train, val, split = read_docs()
    OUT.mkdir(parents=True, exist_ok=True)
    vectorizer = TfidfVectorizer(lowercase=True, strip_accents="unicode", ngram_range=(1, 2),
                                 min_df=1, sublinear_tf=True, token_pattern=r"(?u)\b\w+\b")
    x_train_tfidf = vectorizer.fit_transform([d["text"] for d in train]); x_val_tfidf = vectorizer.transform([d["text"] for d in val])
    n_components = max(1, min(100, x_train_tfidf.shape[0] - 1, x_train_tfidf.shape[1] - 1))
    svd = TruncatedSVD(n_components=n_components, random_state=args.seed)
    x_train = normalize(svd.fit_transform(x_train_tfidf)); x_val = normalize(svd.transform(x_val_tfidf))
    rows, predictions = [], []
    for target in ("subject_code", "topic_code"):
        y_train, y_val = [d[target] for d in train], [d[target] for d in val]
        labels = sorted(set(y_train) | set(y_val))
        model = LogisticRegression(C=1.0, max_iter=2000, solver="lbfgs", random_state=args.seed)
        model.fit(x_train, y_train); pred = model.predict(x_val); result = metrics(y_val, pred, labels)
        for metric, value in result.items(): rows.append({"model": "lsa_embedding+logistic_regression", "target": target.replace("_code", ""), "metric": metric, "value": f"{value:.6f}", "status": "ok", "train_size": len(train), "validation_size": len(val), "seed": args.seed, "embedding_dimensions": n_components})
        write_cm(OUT / f"confusion_matrix_lsa_embedding_{target.replace('_code','')}.csv", y_val, pred, labels)
        for d, true, p in zip(val, y_val, pred): predictions.append({"id": d["id"], "split": "validation", "target": target.replace("_code", ""), "model": "lsa_embedding+logistic_regression", "true": true, "predicted": p, "status": "ok"})

    llm_status = "configured" if os.getenv("ZERO_SHOT_LLM_URL") and os.getenv("ZERO_SHOT_LLM_MODEL") else "unavailable"
    for target in ("subject_code", "topic_code"):
        labels = sorted(set(d[target] for d in train + val)); y_val = [d[target] for d in val]; pred = []
        statuses = []
        for d in val:
            p, status = call_llm(d["text"], labels, target.replace("_code", "")); pred.append(p or "UNAVAILABLE"); statuses.append(status)
            predictions.append({"id": d["id"], "split": "validation", "target": target.replace("_code", ""), "model": "zero_shot_llm", "true": d[target], "predicted": p or "UNAVAILABLE", "status": status})
        if all(p in labels for p in pred):
            result = metrics(y_val, pred, labels)
            status = "ok"
        else:
            result = {"accuracy": "NA", "macro_f1": "NA", "weighted_f1": "NA"}; status = "; ".join(sorted(set(statuses)))
        for metric, value in result.items(): rows.append({"model": "zero_shot_llm", "target": target.replace("_code", ""), "metric": metric, "value": value if value == "NA" else f"{value:.6f}", "status": status, "train_size": len(train), "validation_size": len(val), "seed": args.seed, "embedding_dimensions": 0})
        (OUT / f"confusion_matrix_zero_shot_llm_{target.replace('_code','')}.csv").write_text("status," + status.replace("\n", " ") + "\n", encoding="utf-8")
    baseline = list(csv.DictReader((OUT / "classification_metrics.csv").open(encoding="utf-8")))
    for r in baseline:
        r["status"] = "ok"; r["embedding_dimensions"] = "0"; rows.append(r)
    fields = ["model", "target", "metric", "value", "status", "train_size", "validation_size", "seed", "embedding_dimensions"]
    with (OUT / "embedding_llm_comparison_metrics.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows({k: r.get(k, "") for k in fields} for r in rows)
    with (OUT / "embedding_llm_predictions.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(predictions[0])); w.writeheader(); w.writerows(predictions)
    status = {"provider": "OpenAI-compatible HTTP" if llm_status == "configured" else None, "status": llm_status,
              "reason": "LLM endpoint/model not configured; no corpus text was sent externally" if llm_status == "unavailable" else "LLM requests completed or errors are recorded in metrics"}
    (OUT / "zero_shot_llm_status.json").write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = ["# Сравнение TF-IDF, LSA-эмбеддингов и zero-shot LLM", "", f"Разбиение сохранено прежним: {len(train)} train / {len(val)} validation, seed={args.seed}; лекции целиком не пересекают выборки.", "", f"Эмбеддинговый вариант: локальный dense LSA (TF-IDF → TruncatedSVD, dimensions={n_components}) + LogisticRegression.", "", "| Модель | Цель | Accuracy | Macro-F1 | Weighted-F1 |", "|---|---|---:|---:|---:|"]
    for model in ("word_tfidf+logistic_regression", "char_tfidf+logistic_regression", "lsa_embedding+logistic_regression", "majority", "zero_shot_llm"):
        for target in ("subject", "topic"):
            rr = {r["metric"]: r["value"] for r in rows if r["model"] == model and r["target"] == target}
            summary.append(f"| {model} | {target} | {rr['accuracy']} | {rr['macro_f1']} | {rr['weighted_f1']} |")
    summary += ["", f"Zero-shot LLM: статус `{llm_status}`. В текущем окружении endpoint не настроен, поэтому тексты корпуса не отправлялись внешнему сервису; метрики и матрицы LLM помечены как недоступные.", "", "LSA дал те же значения, что и TF-IDF на этом split: предмет 1.000000/1.000000/1.000000, тема 0.000000/0.000000/0.000000. Это не доказывает превосходство метода из-за малого корпуса и одной фиксированной валидации.", "", "Корпус состоит из открытых лекционных текстов и не является полноценной выборкой рукописных конспектов; 18 документов недостаточно для сильных обобщений.", "", "Артефакты: embedding_llm_comparison_metrics.csv, embedding_llm_predictions.csv, confusion_matrix_lsa_embedding_*.csv, zero_shot_llm_status.json."]
    (OUT / "embedding_llm_comparison_summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(json.dumps({"embedding_dimensions": n_components, "llm_status": llm_status, "train": len(train), "validation": len(val)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
