"""Fixed minimum spread against one that scales with traffic."""

from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

from spikeproof.benchmark import TEST_SEEDS, TUNING_SEEDS, Score, run_pipeline, score
from spikeproof.detector import DetectorConfig
from spikeproof.detectors import EwmaDetector, ScaledEwmaDetector
from spikeproof.simulator import Scenario, generate, random_anomalies

SCENARIOS = {  # traffic settings, burst settings
    "steady": ({}, {}),
    "daily cycle": ({"cycle_amplitude": 0.4}, {}),
    "slow ramp": ({}, {"ramp": 120.0}),
    "small bursts": ({}, {"multiplier": (1.3, 2.0)}),
    "clump 2": ({"clump": 2}, {}),
    "clump 5": ({"clump": 5}, {}),
    "quiet (0.5/s)": ({"base_rate": 0.5}, {}),
    "busy (25/s)": ({"base_rate": 25}, {}),
}


@lru_cache(maxsize=None)
def data(name, seed):
    traffic, bursts = SCENARIOS[name]
    truths = random_anomalies(seed, 7200, count=8, **bursts)
    return truths, generate(Scenario(7200, anomalies=truths, **traffic), seed)


def run(job):
    name, seed, kind, k = job
    truths, events = data(name, seed)
    config = DetectorConfig(start_k=k)
    return score(truths, run_pipeline(events, 7200, config, kind))


def measure(pool, kind, k, seeds):
    return {
        name: sum(pool.map(run, [(name, s, kind, k) for s in seeds]), Score(0, 0, 0, ()))
        for name in SCENARIOS
    }


def main():
    with ProcessPoolExecutor() as pool:
        # Choose k for the scaled detector on the tuning seeds only
        tried = {
            k: measure(pool, ScaledEwmaDetector, k, TUNING_SEEDS)
            for k in (2.0, 2.5, 3.0, 3.5)
        }
        for k, result in tried.items():
            print(f"tuning k={k:g}: mean F1 {sum(s.f1 for s in result.values()) / len(result):.1%}")
        best = max(tried, key=lambda k: sum(s.f1 for s in tried[k].values()))

        columns = {
            "current (k=2)": (EwmaDetector, 2.0),
            "fixed (k=3)": (EwmaDetector, 3.0),
            f"scaled (k={best:g})": (ScaledEwmaDetector, best),
        }
        results = [measure(pool, *c, TEST_SEEDS) for c in columns.values()]

    print("\ntest seeds, precision / recall")
    print("| scenario | " + " | ".join(columns) + " |")
    print("|---|" + "---|" * len(columns))
    for name in SCENARIOS:
        cells = [f"{r[name].precision:.0%} / {r[name].recall:.0%}" for r in results]
        print(f"| {name} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
