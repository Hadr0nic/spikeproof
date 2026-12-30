"""Chart each threshold against real traffic for 1 July 1995.

python experiments/threshold_chart.py data/NASA_access_log_Jul95.gz
"""

import sys
from math import isfinite
from pathlib import Path
from statistics import median

from spikeproof.detector import DetectorConfig
from spikeproof.detectors import EwmaDetector, ScaledEwmaDetector
from spikeproof.logs import read_log
from spikeproof.pipeline import TICK, WINDOW
from spikeproof.rate import SlidingWindow
from spikeproof.models import Event

times, _ = read_log(sys.argv[1])
origin = times[0].replace(hour=0, minute=0, second=0).timestamp()
stamps = [t.timestamp() - origin for t in times if t.timestamp() - origin < 86400]

scaled = ScaledEwmaDetector(DetectorConfig(start_k=3.0))
old = EwmaDetector(DetectorConfig(start_k=2.0))
window, i = SlidingWindow(WINDOW), 0
rates, lines = [], {"scaled": [], "old": []}
for now in range(TICK, 86400 + TICK, TICK):
    count = 0
    while i < len(stamps) and stamps[i] <= now:
        window.add(Event(stamps[i], "log"))
        i, count = i + 1, count + 1
    rate = window.stats(now).rate
    rates.append(rate * 60)
    for name, detector in (("scaled", scaled), ("old", old)):
        detector.update(now, rate, count, count)
        limit = detector.threshold(detector.config.start_k)
        lines[name].append(limit * 60 if isfinite(limit) else None)

top = max(rates) * 1.2


def line(values, color):
    points = " ".join(
        f"{40 + n * TICK / 60:.1f},{320 - 280 * min(v, top) / top:.1f}"
        for n, v in enumerate(values)
        if v is not None
    )
    return f'<polyline points="{points}" fill="none" stroke="{color}"/>'


hours = "".join(
    f'<text x="{40 + h * 60}" y="338" text-anchor="middle">{h:02d}</text>'
    for h in range(25)
)
svg = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1500 350" '
    'font-family="sans-serif" font-size="12">'
    '<rect width="1500" height="350" fill="white"/>'
    f'<text x="40" y="24">Requests per minute. Black: traffic. Red: scaled '
    f'threshold. Blue: old threshold. Top of chart {top:.0f}.</text>{hours}'
    f'{line(rates, "#222")}{line(lines["scaled"], "#d33")}'
    f'{line(lines["old"], "#27c")}</svg>'
)
Path("charts").mkdir(exist_ok=True)
Path("charts/thresholds.svg").write_text(svg)

for name, values in lines.items():
    gaps = [v - r for v, r in zip(values, rates) if v is not None]
    above = sum(g < 0 for g in gaps) / len(gaps)
    print(f"{name}: typical headroom {median(gaps):.0f}/min, "
          f"traffic above threshold {above:.1%} of the time")
