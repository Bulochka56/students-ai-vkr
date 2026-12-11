"""CER/WER и нормализация по data/dataset_protocol.md (п. 4).

Нормализация: нижний регистр, ё=е, пробельные символы схлопываются.
Два варианта: с пунктуацией (keep_punct=True) и без неё (False).
Значения агрегируются «микро»: сумма правок / сумма длин эталона.
"""
from __future__ import annotations

import unicodedata
from collections import Counter

try:  # быстрая реализация, если установлена
    from rapidfuzz.distance import Levenshtein as _Lev

    def edit_distance(a, b) -> int:
        return _Lev.distance(a, b)
except ImportError:  # чистый Python, достаточно для тестов
    def edit_distance(a, b) -> int:
        if len(a) < len(b):
            a, b = b, a
        prev = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            cur = [i]
            for j, cb in enumerate(b, 1):
                cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
            prev = cur
        return prev[-1]


def normalize(text: str, keep_punct: bool = True) -> str:
    t = unicodedata.normalize("NFC", text or "").lower().replace("ё", "е")
    if not keep_punct:
        t = "".join(c for c in t if not unicodedata.category(c).startswith(("P", "S")))
    return " ".join(t.split())


def char_errors(ref: str, hyp: str, keep_punct: bool) -> tuple[int, int]:
    r, h = normalize(ref, keep_punct), normalize(hyp, keep_punct)
    return edit_distance(r, h), len(r)


def word_errors(ref: str, hyp: str, keep_punct: bool) -> tuple[int, int]:
    r, h = normalize(ref, keep_punct).split(), normalize(hyp, keep_punct).split()
    return edit_distance(r, h), len(r)


def bow_errors(ref: str, hyp: str) -> tuple[int, int]:
    """WER без учёта порядка слов (мешок слов, без пунктуации).

    Нужен для страниц, где порядок чтения в эталоне условен (пометки на полях)."""
    r, h = normalize(ref, False).split(), normalize(hyp, False).split()
    matched = sum((Counter(r) & Counter(h)).values())
    return max(len(r) - matched, len(h) - matched), len(r)


def ratio(errors: int, total: int) -> float:
    return errors / total if total else float("nan")


def score_samples(pairs: list[tuple[str, str]], bag_of_words: bool = False) -> dict[str, float]:
    """pairs: [(эталон, гипотеза)]. Возвращает метрики (микро) и CER_macro (среднее по образцам)."""
    acc = {k: [0, 0] for k in ("CER", "CER_nopunct", "WER", "WER_nopunct", "WER_bow_nopunct")}
    macro = []
    for ref, hyp in pairs:
        for key, fn, kp in (("CER", char_errors, True), ("CER_nopunct", char_errors, False),
                            ("WER", word_errors, True), ("WER_nopunct", word_errors, False)):
            e, n = fn(ref, hyp, kp)
            acc[key][0] += e
            acc[key][1] += n
        if bag_of_words:
            e, n = bow_errors(ref, hyp)
            acc["WER_bow_nopunct"][0] += e
            acc["WER_bow_nopunct"][1] += n
        e, n = char_errors(ref, hyp, True)
        macro.append(e / n if n else (0.0 if not normalize(hyp) else 1.0))
    out = {k: ratio(*v) for k, v in acc.items() if bag_of_words or k != "WER_bow_nopunct"}
    out["CER_macro"] = sum(macro) / len(macro) if macro else float("nan")
    return out
