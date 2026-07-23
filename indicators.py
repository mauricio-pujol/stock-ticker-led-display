"""Relative cheap/expensive indicator via z-score.

The z-score answers "how stretched is the current price versus its recent
past?" measured in standard deviations from a moving average:

    z = (price - mean(closes)) / std(closes)

    z <= -2  very cheap        z in [-1, 1)  fair
    z <= -1  cheap             z in [1, 2)   expensive
                               z >= 2        very expensive

Caveat (see README): a low z-score means "stretched down", NOT "will go up".
In a downtrend the price can stay cheap and get cheaper (falling knife), and a
currency with a structural trend can keep re-basing -- hence a bounded lookback
window rather than all-time history. Treat it as context, not a buy button.

Pure functions only: no I/O, no display concerns, so it's trivially testable.
"""

from typing import List, Optional

# Z-score range the gauge is clamped to for display.
Z_CLAMP = 3.0

# Categories, cheap -> expensive.
VERY_CHEAP = "very_cheap"
CHEAP = "cheap"
FAIR = "fair"
EXPENSIVE = "expensive"
VERY_EXPENSIVE = "very_expensive"
UNKNOWN = "unknown"


def zscore(value: float, samples: List[float]) -> Optional[float]:
    """Z-score of `value` against the population of `samples`.

    Returns None if there aren't enough samples, and 0.0 if they're all equal
    (no dispersion -> nothing is stretched).
    """
    n = len(samples)
    if n < 2:
        return None
    mean = sum(samples) / n
    variance = sum((s - mean) ** 2 for s in samples) / n
    std = variance ** 0.5
    if std == 0:
        return 0.0
    return (value - mean) / std


def category(z: Optional[float]) -> str:
    """Bucket a z-score into a cheap/expensive category."""
    if z is None:
        return UNKNOWN
    if z <= -2:
        return VERY_CHEAP
    if z <= -1:
        return CHEAP
    if z < 1:
        return FAIR
    if z < 2:
        return EXPENSIVE
    return VERY_EXPENSIVE


def gauge_position(z: float, width: int, z_clamp: float = Z_CLAMP) -> int:
    """Map a z-score to an x pixel on a gauge of `width` px.

    Cheap (negative z) -> left, expensive (positive z) -> right. Clamped so
    extreme values pin to the edges instead of overflowing.
    """
    clamped = max(-z_clamp, min(z_clamp, z))
    fraction = (clamped + z_clamp) / (2 * z_clamp)
    return round(fraction * (width - 1))
