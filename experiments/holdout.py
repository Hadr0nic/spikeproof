"""Score detectors on days 4 to 28 of the NASA log, unseen while designing.

python experiments/holdout.py data/NASA_access_log_Jul95.gz

Labels come from a fixed offline rule, not from confirmed incidents: at least
twice the median of the 30 minutes either side, for 2 minutes or more.
"""

import sys
from collections import Counter
from statistics import median

from spikeproof.benchmark import run_pipeline
from spikeproof.detector import DetectorConfig
from spikeproof.detectors import EwmaDetector, ScaledEwmaDetector
from spikeproof.logs import read_log
from spikeproof.models import Event

DETECTORS = {
    "old (k=2)": (EwmaDetector, DetectorConfig(start_k=2.0)),
    "scaled": (ScaledEwmaDetector, DetectorConfig(start_k=3.0)),
    "scaled + twice normal": (
        ScaledEwmaDetector,
        DetectorConfig(start_k=3.0, min_ratio=2.0),
    ),
}


def rule_labels(seconds: list[float], duration: int) -> list[tuple[int, int]]:
    counts = Counter(int(s // 60) for s in seconds)
    values = [counts[m] for m in range(duration // 60)]
    labels, start = [], None
    for m, value in enumerate(values + [0]):
        hot = m < len(values) and value > 0 and value >= 2 * median(
            values[max(0, m - 30) : m + 31]
        )
        if hot and start is None:
            start = m
        elif not hot and start is not None:
            if m - start >= 2:
                labels.append((start * 60, m * 60))
            start = None
    return labels


def main() -> None:
    times, _ = read_log(sys.argv[1])
    first = times[0].replace(hour=0, minute=0, second=0).timestamp()
    origin, duration = first + 3 * 86400, 25 * 86400
    seconds = [t.timestamp() - origin for t in times]
    seconds = [s for s in seconds if 0 <= s < duration]
    labels = rule_labels(seconds, duration)
    events = [Event(s, "log") for s in seconds]
    print(f"{len(events)} requests, {len(labels)} bursts labelled by the rule")
    print("| detector | alerts | match a label | labels found |")
    print("|---|---|---|---|")
    for name, (kind, config) in DETECTORS.items():
        bursts = run_pipeline(events, duration, config, kind)
        matched, found = 0, set()
        for burst in bursts:
            hits = [
                i for i, (a, b) in enumerate(labels) if a - 60 <= burst.start <= b + 60
            ]
            matched += bool(hits)
            found.update(hits)
        print(f"| {name} | {len(bursts)} | {matched} | {len(found)} of {len(labels)} |",
              flush=True)


if __name__ == "__main__":
    main()
