"""Run the earthquake test defined in PROTOCOL.md.

python experiments/earthquakes/run.py data/quakes/*.csv
"""

import csv
import sys
from bisect import bisect_right
from datetime import datetime, timezone
from statistics import median

from spikeproof.benchmark import TICK, run_pipeline
from spikeproof.detector import DetectorConfig
from spikeproof.detectors import EwmaDetector, ScaledEwmaDetector
from spikeproof.models import Event

DAY = 86400
COMPRESS = 1440  # one day of data is replayed as 60 seconds
START = datetime(2015, 1, 1, tzinfo=timezone.utc).timestamp()
END = datetime(2025, 1, 1, tzinfo=timezone.utc).timestamp()


def read_quakes(paths):
    """(time, magnitude, depth) in time order, without duplicates."""
    quakes = {}
    for path in paths:
        with open(path, newline="", encoding="utf-8") as file:
            for row in csv.DictReader(file):
                when = datetime.fromisoformat(row["time"].replace("Z", "+00:00"))
                t = when.timestamp()
                if row["type"] == "earthquake" and float(row["mag"]) >= 4.5:
                    if START <= t < END:
                        quakes[row["id"]] = (t, float(row["mag"]), float(row["depth"]))
    return sorted(quakes.values())


def large_quakes(quakes):
    """Magnitude 7+, under 70 km deep. Several within 24 hours count as one."""
    times = []
    for t, mag, depth in quakes:
        if mag >= 7.0 and depth < 70 and (not times or t - times[-1] > DAY):
            times.append(t)
    return times


def detector_alerts(quakes, kind, k):
    """Alert start times, in real Unix time."""
    events = [Event((t - START) / COMPRESS, "usgs") for t, _, _ in quakes]
    duration = int((END - START) / COMPRESS)
    bursts = run_pipeline(events, duration, DetectorConfig(start_k=k), kind)
    return [START + b.start * COMPRESS for b in bursts]


def simple_alerts(quakes, start=START, end=END):
    """Last 24 hours hold at least twice the daily average of the 30 days before."""
    times = [t for t, _, _ in quakes]
    step = TICK * COMPRESS  # 2 hours, like the detectors

    def upto(t):
        return bisect_right(times, t)

    alerts, active = [], False
    now = start + 31 * DAY
    while now <= end:
        last_day = upto(now) - upto(now - DAY)
        average = (upto(now - DAY) - upto(now - 31 * DAY)) / 30
        hot = average > 0 and last_day >= 2 * average
        if hot and not active:
            alerts.append(now)
        active = hot
        now += step
    return alerts


def score(truths, alerts):
    """(found, matching alerts, delays in hours)."""
    delays = []
    for truth in truths:
        later = [a - truth for a in alerts if 0 <= a - truth <= DAY]
        if later:
            delays.append(min(later) / 3600)
    matching = sum(any(0 <= a - t <= DAY for t in truths) for a in alerts)
    return len(delays), matching, delays


def main():
    quakes = read_quakes(sys.argv[1:])
    if not quakes:
        sys.exit("no earthquakes read: pass the CSV files")
    truths = large_quakes(quakes)
    years = sorted({datetime.fromtimestamp(t, timezone.utc).year for t, _, _ in quakes})
    print(f"{len(quakes)} earthquakes, {len(truths)} large ones, "
          f"years {years[0]}-{years[-1]} ({len(years)} of 10)")
    print("| detector | alerts per year | recall | precision | median delay |")
    print("|---|---|---|---|---|")
    results = {
        "EWMA, start_k 2": detector_alerts(quakes, EwmaDetector, 2.0),
        "Scaled EWMA": detector_alerts(quakes, ScaledEwmaDetector, 3.0),
        "Simple: twice 30-day average": simple_alerts(quakes),
    }
    for name, alerts in results.items():
        found, matching, delays = score(truths, alerts)
        precision = f"{matching / len(alerts):.0%} ({matching}/{len(alerts)})" if alerts else "-"
        delay = f"{median(delays):.0f} h" if delays else "-"
        print(f"| {name} | {len(alerts) / 10:.1f} | {found / len(truths):.0%} "
              f"({found}/{len(truths)}) | {precision} | {delay} |")


if __name__ == "__main__":
    main()
