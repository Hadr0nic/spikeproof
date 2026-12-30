"""Score the detector on simulated traffic: python -m spikeproof.benchmark"""

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
from statistics import median

from .detector import BurstDetector, DetectorConfig
from .detectors import EwmaDetector, MadDetector
from .models import Burst, Event
from .rate import SlidingWindow
from .simulator import Anomaly, Scenario, generate, random_anomalies

WINDOW = 60  # seconds
TICK = 5  # seconds between samples


def run_pipeline(
    events: list[Event],
    duration: int,
    config: DetectorConfig,
    kind: type[BurstDetector] = BurstDetector,
) -> list[Burst]:
    """Replay events through the window and detector, without sleeping."""
    window, detector = SlidingWindow(WINDOW), kind(config)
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

    @property
    def f1(self) -> float:
        """One number balancing precision and recall."""
        total = self.detections + self.truths
        return 2 * self.hits / total if total else 0.0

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
    "small bursts": {"multiplier": (1.3, 2.0)},
}
DETECTORS = {"mean/std": BurstDetector, "EWMA": EwmaDetector, "median/MAD": MadDetector}
TUNING_SEEDS = range(10)  # used to choose start_k
TEST_SEEDS = range(100, 120)  # used only for the reported results


def run_once(
    name: str, config: DetectorConfig, kind: type[BurstDetector], seed: int
) -> Score:
    """One simulated run. Depends only on its arguments, so it can run anywhere."""
    options = dict(SCENARIOS[name])
    amplitude = options.pop("cycle_amplitude", 0.0)
    truths = random_anomalies(seed, 7200, count=8, **options)
    scenario = Scenario(7200, cycle_amplitude=amplitude, anomalies=truths)
    events = generate(scenario, seed)
    return score(truths, run_pipeline(events, scenario.duration, config, kind))


def evaluate(
    name: str,
    config: DetectorConfig,
    kind: type[BurstDetector],
    seeds: range,
    pool: ProcessPoolExecutor,
) -> Score:
    runs = pool.map(partial(run_once, name, config, kind), seeds)
    return sum(runs, Score(0, 0, 0, ()))


def best_k(kind: type[BurstDetector], pool: ProcessPoolExecutor) -> float:
    """The start_k with the highest average F1 on the tuning seeds."""

    def average_f1(k: float) -> float:
        config = DetectorConfig(start_k=k)
        return sum(
            evaluate(name, config, kind, TUNING_SEEDS, pool).f1 for name in SCENARIOS
        )

    return max((2.0, 2.5, 3.0, 3.5, 4.0), key=average_f1)


def main() -> None:
    print("| detector | start_k | scenario | precision | recall | median delay |")
    print("|---|---|---|---|---|---|")
    with ProcessPoolExecutor() as pool:  # one worker per CPU core
        for label, kind in DETECTORS.items():
            k = best_k(kind, pool)
            for name in SCENARIOS:
                config = DetectorConfig(start_k=k)
                result = evaluate(name, config, kind, TEST_SEEDS, pool)
                delay = f"{median(result.delays):.0f} s" if result.delays else "-"
                print(
                    f"| {label} | {k:g} | {name} | {result.precision:.0%} "
                    f"| {result.recall:.0%} | {delay} |",
                    flush=True,
                )


if __name__ == "__main__":
    main()
