"""The scoring formulas, kept apart so they can be tested on tiny examples."""
import math


def precision_at_k(ranked: list[str], relevant: set[str], k: int = 3) -> float:
    """Share of the first k places that hold a relevant product. Empty places count as wrong."""
    return len(set(ranked[:k]) & relevant) / k


def reciprocal_rank(ranked: list[str], relevant: set[str], k: int = 3) -> float:
    """1 if the first result is relevant, 1/2 if the second is the first good one, 0 if none in k."""
    return next((1 / n for n, pid in enumerate(ranked[:k], start=1) if pid in relevant), 0.0)


def percentile(values: list[float], p: float) -> float:
    """p95 = the time that 95% of searches do not exceed (nearest-rank method)."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)]
