"""Can settings alone fix clumpy traffic? Uses the tuning seeds only."""

from itertools import product

from spikeproof.benchmark import TUNING_SEEDS, Score, run_pipeline, score
from spikeproof.detector import DetectorConfig
from spikeproof.detectors import EwmaDetector
from spikeproof.simulator import Scenario, generate, random_anomalies

CLUMPS = (1, 2, 5)


def measure(clump, config, seeds=TUNING_SEEDS):
    total = Score(0, 0, 0, ())
    for seed in seeds:
        truths = random_anomalies(seed, 7200, count=8)
        events = generate(Scenario(7200, anomalies=truths, clump=clump), seed)
        total += score(truths, run_pipeline(events, 7200, config, EwmaDetector))
    return total


print("precision/recall for each clump size")
print("| start_k | min_std | " + " | ".join(f"clump {c}" for c in CLUMPS) + " |")
print("|---|---|" + "---|" * len(CLUMPS))
for k, floor in product((2.0, 3.0, 4.0, 6.0), (0.5, 1.0)):
    config = DetectorConfig(start_k=k, min_std=floor)
    cells = [measure(c, config) for c in CLUMPS]
    text = " | ".join(f"{s.precision:.0%} / {s.recall:.0%}" for s in cells)
    print(f"| {k:g} | {floor:g} | {text} |", flush=True)
