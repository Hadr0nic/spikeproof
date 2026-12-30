"""The live path: events come in, ticks produce status and save results."""

from dataclasses import dataclass
from math import isfinite

from .detector import BurstDetector, DetectorConfig
from .detectors import ScaledEwmaDetector
from .models import Burst, Event
from .rate import SlidingWindow
from .storage import Storage

WINDOW = 60  # seconds, same as the benchmark
TICK = 5  # seconds between calls to tick(), same as the benchmark
MAX_CLOCK_SKEW = 60  # how far in the future a timestamp may be


@dataclass(frozen=True, slots=True)
class Status:
    time: float
    rate: float
    threshold: float | None  # None while the detector is still learning
    in_burst: bool
    finished: Burst | None


class Monitor:
    """Not thread safe: call it from one thread or one event loop."""

    def __init__(self, storage: Storage, detector: BurstDetector | None = None):
        self.storage = storage
        self.detector = detector or ScaledEwmaDetector(DetectorConfig(start_k=3.0))
        self.window = SlidingWindow(WINDOW)
        self._unsaved: list[Event] = []
        self._new_events = 0
        self._new_value = 0.0

    def ingest(self, event: Event, now: float) -> None:
        if event.timestamp > now + MAX_CLOCK_SKEW:
            raise ValueError("timestamp is too far in the future")
        self._unsaved.append(event)
        # Old events are stored, but are not part of current traffic
        if event.timestamp > now - WINDOW:
            self.window.add(event)
            self._new_events += 1
            self._new_value += event.value

    def flush(self) -> None:
        """Save buffered events. They stay buffered if the write fails."""
        if self._unsaved:
            self.storage.add_events(self._unsaved)
            self._unsaved = []

    def tick(self, now: float) -> Status:
        self.flush()
        rate = self.window.stats(now).rate
        burst = self.detector.update(now, rate, self._new_events, self._new_value)
        self._new_events, self._new_value = 0, 0.0
        if burst:
            self.storage.add_burst(burst)

        threshold = self.detector.threshold(self.detector.config.start_k)
        return Status(
            time=now,
            rate=rate,
            threshold=threshold if isfinite(threshold) else None,
            in_burst=self.detector.in_burst,
            finished=burst,
        )
