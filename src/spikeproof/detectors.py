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
