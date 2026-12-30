"""How does the default detector cope with clumpy traffic? Settings unchanged."""

from statistics import median

from spikeproof.benchmark import TEST_SEEDS, Score, run_pipeline, score
from spikeproof.detector import DetectorConfig
from spikeproof.detectors import EwmaDetector
from spikeproof.simulator import Scenario, generate, random_anomalies

print("| clump | precision | recall | false alarms per run | median delay |")
print("|---|---|---|---|---|")
for clump in (1, 2, 5, 10):
    total = Score(0, 0, 0, ())
    for seed in TEST_SEEDS:
        truths = random_anomalies(seed, 7200, count=8)
        events = generate(Scenario(7200, anomalies=truths, clump=clump), seed)
        config = DetectorConfig(start_k=2.0)
        total += score(truths, run_pipeline(events, 7200, config, EwmaDetector))
    false_alarms = (total.detections - total.hits) / len(TEST_SEEDS)
    delay = f"{median(total.delays):.0f} s" if total.delays else "-"
    print(
        f"| {clump} | {total.precision:.0%} | {total.recall:.0%} "
        f"| {false_alarms:.1f} | {delay} |"
    )
