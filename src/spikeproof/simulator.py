"""Reproducible synthetic traffic with known bursts (the ground truth)."""

from dataclasses import dataclass
from math import pi, sin
from random import Random

from .models import Event


@dataclass(frozen=True, slots=True)
class Anomaly:
    """A burst we inject on purpose. Times are seconds from the start."""

    start: float
    end: float
    multiplier: float  # peak traffic relative to normal
    ramp: float = 0.0  # seconds taken to climb to the peak

    def factor(self, t: float) -> float:
        if not self.start <= t < self.end:
            return 1.0
        progress = min(1.0, (t - self.start) / self.ramp) if self.ramp else 1.0
        return 1.0 + (self.multiplier - 1.0) * progress


@dataclass(frozen=True, slots=True)
class Scenario:
    duration: int = 3600  # seconds
    base_rate: float = 5.0  # average events per second
    cycle_amplitude: float = 0.0  # 0.3 means traffic swings by 30 percent
    cycle_period: float = 3600.0
    anomalies: tuple[Anomaly, ...] = ()

    def rate_at(self, t: float) -> float:
        rate = self.base_rate * (
            1 + self.cycle_amplitude * sin(2 * pi * t / self.cycle_period)
        )
        for anomaly in self.anomalies:
            rate *= anomaly.factor(t)
        return rate


def generate(scenario: Scenario, seed: int) -> list[Event]:
    """Random (Poisson) arrivals. The same seed gives the same events."""
    rng = Random(seed)
    events = []
    for second in range(scenario.duration):
        rate = scenario.rate_at(second)
        if rate <= 0:
            continue
        offset = rng.expovariate(rate)
        while offset < 1:
            events.append(Event(second + offset, "simulator"))
            offset += rng.expovariate(rate)
    return events


def random_anomalies(
    seed: int,
    duration: int,
    count: int,
    lead_in: int = 600,
    multiplier: tuple[float, float] = (2.0, 6.0),
    length: tuple[int, int] = (30, 180),
    ramp: float = 0.0,
) -> tuple[Anomaly, ...]:
    """Non-overlapping bursts, one per equal slot after a quiet lead-in."""
    rng = Random(seed)
    slot = (duration - lead_in) // count if count > 0 else 0
    if slot < 2 * length[1]:
        raise ValueError("duration is too short for that many bursts")
    anomalies = []
    for i in range(count):
        size = rng.randint(*length)
        start = lead_in + i * slot + rng.randint(0, slot - 2 * size)
        anomalies.append(
            Anomaly(start, start + size, rng.uniform(*multiplier), ramp)
        )
    return tuple(anomalies)
