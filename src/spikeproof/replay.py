"""Run the detectors over a real log: python -m spikeproof.replay FILE LABELS [days]"""

import csv
import sys
from datetime import datetime, timedelta

from .benchmark import run_pipeline
from .detector import DetectorConfig
from .detectors import EwmaDetector, ScaledEwmaDetector
from .logs import read_log
from .models import Event

DETECTORS = {
    "scaled (default)": (ScaledEwmaDetector, DetectorConfig(start_k=3.0)),
    "EWMA, start_k 2": (EwmaDetector, DetectorConfig(start_k=2.0)),
}


def read_labels(path: str, zone) -> list[tuple[float, float]]:
    """Rows of date,start,end in the log's own time zone."""

    def stamp(date: str, clock: str) -> float:
        when = datetime.strptime(f"{date} {clock}", "%Y-%m-%d %H:%M")
        return when.replace(tzinfo=zone).timestamp()

    with open(path, newline="") as file:
        return [
            (stamp(row["date"], row["start"]), stamp(row["date"], row["end"]))
            for row in csv.DictReader(file)
        ]


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit("usage: python -m spikeproof.replay FILE LABELS [days]")
    times, _ = read_log(sys.argv[1])
    days = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    zone = times[0].tzinfo
    first = times[0].replace(hour=0, minute=0, second=0)
    limit = first + timedelta(days=days)
    origin, duration = first.timestamp(), days * 86400
    events = [Event(t.timestamp() - origin, "log") for t in times if t < limit]
    labels = read_labels(sys.argv[2], zone)

    for name, (kind, config) in DETECTORS.items():
        bursts = run_pipeline(events, duration, config, kind)
        found = set()
        rows = []
        for burst in bursts:
            start = origin + burst.start
            match = [
                i for i, (a, b) in enumerate(labels) if a - 60 <= start <= b + 60
            ]
            found.update(match)
            rows.append((start, burst.duration, burst.peak_rate * 60, bool(match)))

        matched = sum(row[3] for row in rows)
        print(f"\n{name}: {len(rows)} alerts, {matched} match a label; "
              f"{len(found)} of {len(labels)} labelled bursts found")
        for start, length, peak, hit in rows[:15]:
            when = datetime.fromtimestamp(start, zone)
            print(f"  {when:%d %b %H:%M}  {length:4.0f} s  peak {peak:4.0f}/min"
                  f"{'  <- labelled' if hit else ''}")
        if len(rows) > 15:
            print(f"  ... and {len(rows) - 15} more")


if __name__ == "__main__":
    main()
