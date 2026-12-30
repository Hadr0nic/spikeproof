"""Other ways to define "normal". The burst state machine stays the same."""

from collections import deque
from math import sqrt
from statistics import median

from .detector import BurstDetector


class EwmaDetector(BurstDetector):
    """Recent samples count more, so it follows changing traffic faster."""

    ALPHA = 0.05  # higher forgets the past faster

    def _center_spread(self, values: deque[float]) -> tuple[float, float]:
        mean, variance = values[0], 0.0
        for value in values:
            diff = value - mean
            mean += self.ALPHA * diff
            variance = (1 - self.ALPHA) * (variance + self.ALPHA * diff * diff)
        return mean, sqrt(variance)


class MadDetector(BurstDetector):
    """Median and median absolute deviation, which resist outliers."""

    def _center_spread(self, values: deque[float]) -> tuple[float, float]:
        center = median(values)
        mad = median(abs(value - center) for value in values)
        return center, 1.4826 * mad  # comparable to a std dev on normal data


class ScaledEwmaDetector(EwmaDetector):
    """EWMA whose minimum spread follows how busy and how clumpy traffic is."""

    WINDOW = 60  # seconds, must match the rate window

    def __init__(self, config=None):
        super().__init__(config)
        self._squared_changes: deque[float] = deque(maxlen=self.config.history)
        self._previous: tuple[float, float] | None = None  # (time, value)
        self._tick = 0.0

    def update(self, now, rate, new_events, new_value):
        # Skip warm-up. Learn from changes between neighbouring samples.
        if self._first_seen is not None and now - self._first_seen >= self.config.settle:
            if self._previous is not None:
                self._tick = now - self._previous[0]
                self._squared_changes.append((new_value - self._previous[1]) ** 2)
            self._previous = (now, new_value)
        return super().update(now, rate, new_events, new_value)

    def _dispersion(self, mean_rate: float) -> float:
        """Variance relative to plain Poisson traffic (1 means Poisson)."""
        if not self._squared_changes or mean_rate <= 0 or self._tick <= 0:
            return 1.0
        # Drop the largest 10% so that the edges of bursts do not count
        ordered = sorted(self._squared_changes)
        kept = ordered[: max(1, int(len(ordered) * 0.9))]
        # 0.623 corrects for the trimming, 2 for differencing two samples
        variance = sum(kept) / len(kept) / 0.623 / 2
        return max(1.0, variance / (mean_rate * self._tick))

    def threshold(self, k: float) -> float:
        if len(self._baseline) < self.config.min_samples:
            return float("inf")
        center, spread = self._center_spread(self._baseline)
        floor = sqrt(self._dispersion(center) * max(center, 0.0) / self.WINDOW)
        return center + k * max(spread, floor, 0.1)
