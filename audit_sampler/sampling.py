"""Attribute sample sizing, selection and evaluation (binomial, no lookup tables)."""
from __future__ import annotations

import math

import pandas as pd


def _binom_cdf(k: int, n: int, p: float) -> float:
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))


def sample_size(confidence: float = 0.95, tolerable: float = 0.05, expected: float = 0.0, max_n: int = 2000) -> int:
    """Smallest n where finding ceil(n * expected) deviations still supports the
    conclusion that the true rate is below `tolerable` at the given confidence.
    Reproduces the AICPA attribute-sampling table (e.g. 95%/5%/0% -> 59)."""
    for n in range(1, max_n + 1):
        k = math.ceil(n * expected) if expected > 0 else 0
        if _binom_cdf(k, n, tolerable) <= 1 - confidence:
            return n
    raise ValueError("Sample size exceeds max_n; loosen the parameters")


def upper_deviation_limit(deviations: int, n: int, confidence: float = 0.95) -> float:
    """One-sided upper bound on the population deviation rate (Clopper-Pearson)."""
    if deviations >= n:
        return 1.0
    lo, hi = deviations / n, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if _binom_cdf(deviations, n, mid) > 1 - confidence:
            lo = mid
        else:
            hi = mid
    return hi


def select_sample(population: pd.DataFrame, n: int, seed: int, key_item_threshold: float | None = None) -> pd.DataFrame:
    """Every item at or above the key-item threshold is tested; the rest is a
    seeded simple random sample, so a reviewer can re-perform the selection."""
    if key_item_threshold is None:
        key = population.iloc[0:0]
    else:
        key = population[population["amount"] >= key_item_threshold]
    rest = population.drop(key.index)
    rand = rest.sample(n=min(n, len(rest)), random_state=seed)
    out = pd.concat([key.assign(selection="Key item (>= threshold)"), rand.assign(selection="Random")])
    return out.reset_index(drop=True)
