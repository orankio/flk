"""Small dependency-free text utilities and BM25 retrieval."""
from __future__ import annotations

import math
import re
from collections import Counter

STOPWORDS = frozenset("""a an and are as at be been but by did do does for from had has have he her his i in is it its
me my no not of on or our she so that the their them then there these they this those to was we were what when where
which who why will with you your yourself myself personally ever actually own self yes""".split())


def stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)]
            break
    if len(word) > 3 and word[-1] == word[-2] and word[-1] not in "aeiouls":
        word = word[:-1]
    return word[:-1] if len(word) > 3 and word.endswith("e") else word


def terms(text: str) -> list[str]:
    return [stem(w) for w in re.findall(r"[^\W_]+", text.lower()) if w not in STOPWORDS]


def rank(query: str, documents: list[str], k1: float = 1.5, b: float = 0.75) -> list[tuple[int, float]]:
    """BM25 scores, best first; ties keep the newest document first."""
    if not documents:
        return []
    split = [Counter(terms(d)) for d in documents]
    average = sum(sum(c.values()) for c in split) / len(split) or 1.0
    wanted = set(terms(query))
    frequency = {t: sum(t in c for c in split) for t in wanted}
    scores = []
    for index, counts in enumerate(split):
        length = sum(counts.values())
        score = 0.0
        for term in wanted:
            if counts[term]:
                idf = math.log(1 + (len(split) - frequency[term] + 0.5) / (frequency[term] + 0.5))
                score += idf * counts[term] * (k1 + 1) / (counts[term] + k1 * (1 - b + b * length / average))
        scores.append((index, score))
    return sorted(scores, key=lambda pair: (-pair[1], -pair[0]))
