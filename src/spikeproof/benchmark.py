"""Score the detector on simulated traffic: python -m spikeproof.benchmark"""

from dataclasses import dataclass
from statistics import median

from .detector import BurstDetector, DetectorConfig
from .models import Burst, Event
from .rate import SlidingWindow
from .simulator import Anomaly, Scenario, generate, random_anomalies

WINDOW = 60  # seconds
TICK = 5  # seconds between samples


def run_pipeline(
    events: list[Event], duration: int, config: DetectorConfig
) -> list[Burst]:
    """Replay events through the window and detector, without sleeping."""
    window, detector = SlidingWindow(WINDOW), BurstDetector(config)
    events = sorted(events, key=lambda e: e.timestamp)
    bursts, i = [], 0
    # Run one window past the end so that an open burst can close
    for now in range(TICK, duration + WINDOW + TICK, TICK):
        count, value = 0, 0.0
        while i < len(events) and events[i].timestamp <= now:
            window.add(events[i])
            count += 1
            value += events[i].value
            i += 1
        burst = detector.update(now, window.stats(now).rate, count, value)
        if burst:
            bursts.append(burst)
    return bursts


@dataclass(frozen=True)
class Score:
    hits: int
    detections: int
    truths: int
    delays: tuple[float, ...]

    @property
    def precision(self) -> float:
        return self.hits / self.detections if self.detections else 0.0

    @property
    def recall(self) -> float:
        return self.hits / self.truths if self.truths else 0.0

    def __add__(self, other: "Score") -> "Score":
        return Score(
            self.hits + other.hits,
            self.detections + other.detections,
            self.truths + other.truths,
            self.delays + other.delays,
        )


def score(truths: tuple[Anomaly, ...], bursts: list[Burst]) -> Score:
    """A hit starts during a real burst (or one tick after it).

    Each real burst counts once, so extra detections are false alarms.
    """
    unused = list(bursts)
    delays = []
    for truth in truths:
        for burst in unused:
            if truth.start <= burst.start <= truth.end + TICK:
                delays.append(burst.start - truth.start)
                unused.remove(burst)
                break
    return Score(len(delays), len(bursts), len(truths), tuple(delays))


SCENARIOS = {
    "steady": {},
    "daily cycle": {"cycle_amplitude": 0.4},
    "slow ramp": {"ramp": 120.0},
}


def evaluate(name: str, config: DetectorConfig, runs: int = 20) -> Score:
    options = dict(SCENARIOS[name])
    ramp = options.pop("ramp", 0.0)
    total = Score(0, 0, 0, ())
    for seed in range(runs):
        truths = random_anomalies(seed, 7200, count=8, ramp=ramp)
        scenario = Scenario(duration=7200, anomalies=truths, **options)
        bursts = run_pipeline(generate(scenario, seed), scenario.duration, config)
        total += score(truths, bursts)
    return total


def main() -> None:
    print("| scenario | start_k | precision | recall | median delay |")
    print("|---|---|---|---|---|")
    for name in SCENARIOS:
        for k in (2.0, 3.0, 4.0):
            result = evaluate(name, DetectorConfig(start_k=k))
            delay = f"{median(result.delays):.0f} s" if result.delays else "-"
            print(
                f"| {name} | {k:g} | {result.precision:.0%} "
                f"| {result.recall:.0%} | {delay} |"
            )


if __name__ == "__main__":
    main()
