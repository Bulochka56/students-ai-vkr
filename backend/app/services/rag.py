"""Простой лексический retrieval для чата по тексту конкретной заметки."""
import re

STOP = {
    "что", "такое", "как", "кто", "на", "и", "в", "ли", "для", "по", "с",
    "сколько", "какой", "каких", "зачем", "где", "когда", "почему", "около",
}


def answer_from_pages(question: str, pages):
    terms = [
        t.lower()
        for t in re.findall(r"[\wА-Яа-яЁё-]+", question)
        if len(t) > 2 and t.lower() not in STOP
    ]
    best = None
    for page in pages:
        for fragment in re.split(r"(?<=[.!?])\s+", page.text.strip()):
            score = sum(1 for t in terms if t in fragment.lower())
            # Частичное совпадение не подтверждает запрошенный факт.
            if terms and score / len(terms) >= 0.8 and (best is None or score > best[0]):
                best = (score, page.index, fragment.strip())
    if best is None:
        return None
    return best[1], best[2]

