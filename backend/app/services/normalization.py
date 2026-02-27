from __future__ import annotations

from collections.abc import Sequence


def zscore(values: Sequence[float]) -> list[float]:
    if not values:
        return []

    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    std = variance**0.5
    if std == 0:
        return [0.0 for _ in values]

    return [(value - mean) / std for value in values]


def minmax(values: Sequence[float]) -> list[float]:
    if not values:
        return []

    min_value = min(values)
    max_value = max(values)
    spread = max_value - min_value
    if spread == 0:
        return [0.0 for _ in values]

    # Center to [-1, 1] so 0 remains league-average neutral for weighting.
    return [((value - min_value) / spread) * 2.0 - 1.0 for value in values]


def normalize(values: Sequence[float], method: str) -> list[float]:
    if method == "zscore":
        return zscore(values)
    if method == "minmax":
        return minmax(values)
    raise ValueError(f"Unsupported normalization method: {method}")
