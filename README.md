# Spikeproof

A small service that detects traffic bursts in real time. It scores well on simulated traffic and **poorly on the one real server log tested**; both results are measured below.

![Dashboard showing two detected bursts](docs/dashboard.png)

## Run it

```bash
docker build -t spikeproof .
docker run --rm -p 127.0.0.1:8000:8000 -v spikeproof-data:/data spikeproof
```

Open http://localhost:8000. For demo traffic, run this from a local install as soon as the server starts (takes 10 minutes):

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m spikeproof.sender
```

## How it works

Events → 60 s sliding window → detector (every 5 s) → SQLite and WebSocket → dashboard

- The threshold is learned from past normal traffic. Burst samples are excluded, so a spike cannot raise its own threshold.
- A burst starts at a high threshold and ends at a lower one, to avoid flapping.
- An increase lasting 10 minutes is treated as the new normal.

## Results

Simulated traffic, 20 runs of 8 bursts per scenario. `start_k` was chosen on separate runs. Cells show precision / recall / median detection delay.

| Scenario | mean/std | EWMA | median/MAD |
|---|---|---|---|
| Steady | 100% / 100% / 9 s | 100% / 100% / 6 s | 100% / 100% / 9 s |
| Daily cycle | 99% / 89% / 15 s | 93% / 95% / 7 s | 97% / 88% / 15 s |
| Slow ramp | 99% / 94% / 41 s | 99% / 98% / 34 s | 99% / 95% / 41 s |
| Small bursts | 100% / 96% / 30 s | 99% / 99% / 22 s | 100% / 96% / 30 s |

These runs use plain Poisson traffic. Reproduce with `python -m spikeproof.benchmark`.

### Clumpy, quiet and busy traffic

Real events often arrive in groups. With groups of 5, plain EWMA with `start_k` 2 fell to 21% precision. A variant whose minimum spread scales with traffic did much better in simulation. Cells show precision / recall.

| Scenario | EWMA, `start_k` 2 (default) | EWMA, `start_k` 3 | Scaled |
|---|---|---|---|
| Steady | 100% / 100% | 100% / 100% | 100% / 100% |
| Daily cycle | 93% / 95% | 100% / 96% | 100% / 95% |
| Slow ramp | 99% / 98% | 100% / 84% | 99% / 91% |
| Small bursts | 99% / 99% | 100% / 65% | 100% / 86% |
| Groups of 2 | 58% / 94% | 100% / 99% | 100% / 99% |
| Groups of 5 | 21% / 76% | 86% / 96% | 99% / 96% |
| Quiet (0.5/s) | 100% / 65% | 100% / 2% | 100% / 94% |
| Busy (25/s) | 41% / 93% | 98% / 100% | 99% / 100% |

The scaled variant misses more slow ramps and small bursts, in exchange for far fewer false alarms. Reproduce with `python experiments/compare_scaled.py`.

## Real server logs

Replayed on the July 1995 [NASA-HTTP](https://ita.ee.lbl.gov/html/contrib/NASA-HTTP.html) logs, days 4 to 28 (1.68 million requests). The 106 labelled bursts come from a fixed offline rule (at least twice the median of the 30 minutes either side, for 2 minutes or more). They are not confirmed incidents.

| Detector | Alerts | Alerts matching a label | Labels found |
|---|---|---|---|
| EWMA, `start_k` 2 (default) | 49 | 1 | 1 of 106 |
| Scaled | 350 | 13 | 13 of 106 |
| Scaled, at least twice normal | 110 | 10 | 10 of 106 |

No version works well here. The scaled detector was the default until this test showed it raising about 14 alerts a day, against about 2 for plain EWMA. The default was switched back, although it misses nearly every labelled burst. Requiring twice the normal rate also caught only 1% of slow ramps and no small bursts in simulation, so it is off by default.

Reproduce with `python experiments/holdout.py data/NASA_access_log_Jul95.gz`.

## Earthquake catalogue

USGS, magnitude 4.5+, 2015 to 2024, one day replayed as 60 s. Rules were committed before the run ([protocol](experiments/earthquakes/PROTOCOL.md)). A burst counts as real after a shallow magnitude 7+ earthquake, which is only a stand-in.

| Detector | Alerts per year | Recall | Precision | Median delay |
|---|---|---|---|---|
| EWMA, `start_k` 2 (default) | 0.9 | 9% | 89% | 6 h |
| Scaled EWMA | 6.5 | 38% | 51% | 3 h |
| Simple: twice 30-day average | 15.5 | 49% | 32% | 4 h |

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/events` | Send up to 1000 events: `[{"source": "web", "value": 1}]` |
| GET | `/summary` | Totals |
| GET | `/bursts` | Recent bursts |
| WS | `/ws` | Live status |

Interactive docs are at `/docs`.

## Limitations

- **Performed poorly on the one real log tested** (see above), with rule-based labels. Other traffic is untested.
- Simulated results did not predict results on that log.
- Detects spikes only, not drops or outages.
- The 60 s window delays the end of a burst by about a minute.
- After an idle start or an outage, ordinary traffic can look like a burst.
- No authentication. Keep it off public networks.
- A crash can lose about 5 s of events, and failed burst writes are not retried.

## Next steps

Collect confirmed incident labels, then redesign the baseline for daily cycles and test it on data not used for design.
