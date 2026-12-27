"""Send demo traffic with two bursts: python -m spikeproof.sender"""

import json
import time
from urllib.request import Request, urlopen

from .simulator import Anomaly, Scenario, generate

URL = "http://127.0.0.1:8000/events"
# Quiet for long enough to learn normal traffic, then two 4x bursts
DEMO = Scenario(duration=600, anomalies=(Anomaly(270, 330, 4), Anomaly(450, 510, 4)))


def post(count: int) -> None:
    body = json.dumps([{"source": "demo"}] * count).encode()
    request = Request(URL, body, {"Content-Type": "application/json"})
    with urlopen(request, timeout=5):
        pass


def main() -> None:
    per_second = [0] * DEMO.duration
    for event in generate(DEMO, seed=1):
        per_second[int(event.timestamp)] += 1

    began = time.monotonic()
    for second, count in enumerate(per_second):
        time.sleep(max(0.0, began + second - time.monotonic()))
        if count:
            post(count)
        if second % 30 == 0:
            burst = DEMO.rate_at(second) > DEMO.base_rate
            print(f"{second:3d} s  {'BURST' if burst else 'normal'}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
