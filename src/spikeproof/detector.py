"""Adaptive burst detector: a small two-state machine (normal / burst)."""

from collections import deque
from dataclasses import dataclass
from statistics import fmean, pstdev

from .models import Burst


@dataclass(frozen=True, slots=True)
class DetectorConfig:
    start_k: float = 3.0  # std devs above the mean to start a burst
    end_k: float = 1.0  # must fall back to this to end it
    min_std: float = 0.5  # stops a flat baseline flagging tiny changes
    min_samples: int = 30  # baseline size needed before detecting
    history: int = 300  # baseline size limit
    settle: float = 60.0  # seconds ignored while the rate window fills
    max_duration: float = 600.0  # after this, treat it as the new normal
    min_ratio: float = 0.0  # a burst must also be this many times normal


@dataclass(slots=True)
class _OpenBurst:
    start: float
    end_level: float
    peak_rate: float
    event_count: int = 0
    total_value: float = 0.0


class BurstDetector:
    def __init__(self, config: DetectorConfig | None = None) -> None:
        self.config = config or DetectorConfig()
        self._baseline: deque[float] = deque(maxlen=self.config.history)
        self._burst: _OpenBurst | None = None
        self._first_seen: float | None = None

    @property
    def in_burst(self) -> bool:
        return self._burst is not None

    def threshold(self, k: float) -> float:
        """Level k std devs above normal, or infinity while still learning."""
        if len(self._baseline) < self.config.min_samples:
            return float("inf")
        center, spread = self._center_spread(self._baseline)
        return center + k * max(spread, self.config.min_std)

    def start_level(self) -> float:
        """The rate that must be exceeded for a burst to start."""
        level = self.threshold(self.config.start_k)
        if len(self._baseline) < self.config.min_samples or not self.config.min_ratio:
            return level
        center, _ = self._center_spread(self._baseline)
        return max(level, self.config.min_ratio * center)

    def _center_spread(self, values: deque[float]) -> tuple[float, float]:
        """What "normal" looks like. Subclasses override this."""
        return fmean(values), pstdev(values)

    def update(
        self, now: float, rate: float, new_events: int, new_value: float
    ) -> Burst | None:
        """Feed one sample. Returns a Burst at the moment one finishes.

        new_events and new_value cover arrivals since the previous call.
        """
        if self._first_seen is None:
            self._first_seen = now
        if now - self._first_seen < self.config.settle:
            return None

        if self._burst is None:
            # Judge against the past only, before learning from this sample
            if rate <= self.start_level():
                self._baseline.append(rate)
                return None
            self._burst = _OpenBurst(now, self.threshold(self.config.end_k), rate)

        burst = self._burst
        timed_out = now - burst.start >= self.config.max_duration

        if rate <= burst.end_level:
            self._burst = None
            self._baseline.append(rate)
            return self._finish(burst, now)

        burst.event_count += new_events
        burst.total_value += new_value
        burst.peak_rate = max(burst.peak_rate, rate)

        if timed_out:
            self._burst = None
            self._baseline.clear()  # learn the new level
            return self._finish(burst, now)
        return None

    @staticmethod
    def _finish(burst: _OpenBurst, end: float) -> Burst:
        return Burst(
            burst.start, end, burst.event_count, burst.total_value, burst.peak_rate
        )
