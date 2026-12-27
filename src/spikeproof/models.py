"""Core domain types. No I/O and no framework imports."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class Event:
    """One observed unit of activity, such as a request or a log line."""

    timestamp: float  # Unix time, in seconds
    source: str
    value: float = 1.0  # weight of the event, e.g. cost or size

    def __post_init__(self) -> None:
        if not isfinite(self.timestamp):
            raise ValueError("timestamp must be finite")
        if not self.source.strip():
            raise ValueError("source must not be empty")
        if not isfinite(self.value) or self.value < 0:
            raise ValueError("value must be finite and non-negative")


@dataclass(frozen=True, slots=True)
class Burst:
    """A finished period during which activity was abnormally high."""

    start: float
    end: float
    event_count: int  # number of events
    total_value: float  # sum of their values
    peak_rate: float  # highest value per second seen

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError("end must not be before start")

    @property
    def duration(self) -> float:
        return self.end - self.start
