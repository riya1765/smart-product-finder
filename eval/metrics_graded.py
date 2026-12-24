"""Scores for marks of 2 (correct), 1 (partly) and 0 (wrong). `marks` lists them in result order."""
import math


def hit_rate(marks: list[int], k: int = 5) -> float:
    """1 if at least one of the first k results is fully correct (2), otherwise 0."""
    return float(2 in marks[:k])


def reciprocal_rank(marks: list[int], k: int = 5) -> float:
    """1 / position of the first fully correct result: 1st -> 1, 2nd -> 0.5, none in k -> 0."""
    return next((1 / n for n, mark in enumerate(marks[:k], start=1) if mark == 2), 0.0)


def _dcg(marks: list[int]) -> float:
    # A 2 is worth 3 points, a 1 is worth 1 point. Lower positions count less.
    return sum((2**mark - 1) / math.log2(n + 1) for n, mark in enumerate(marks, start=1))


def ndcg(marks: list[int], all_marks: list[int], k: int = 5) -> float:
    """How close the order is to the best possible one, from 0 to 1.
    all_marks: every mark for this query, from all modes. The best order puts the highest first."""
    best = _dcg(sorted(all_marks, reverse=True)[:k])
    return _dcg(marks[:k]) / best if best else 0.0
