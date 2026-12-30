# Spikeproof

A small service that detects traffic bursts in real time, with a benchmark that measures how well it does so.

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

Real events often arrive in groups. With groups of 5, the EWMA detector above fell to 21% precision. The default detector is now EWMA with a minimum spread that scales with how busy and clumpy the traffic is (`start_k = 3`). Cells show precision / recall.

| Scenario | EWMA, `start_k` 2 | EWMA, `start_k` 3 | Scaled (default) |
|---|---|---|---|
| Steady | 100% / 100% | 100% / 100% | 100% / 100% |
| Daily cycle | 93% / 95% | 100% / 96% | 100% / 95% |
| Slow ramp | 99% / 98% | 100% / 84% | 99% / 91% |
| Small bursts | 99% / 99% | 100% / 65% | 100% / 86% |
| Groups of 2 | 58% / 94% | 100% / 99% | 100% / 99% |
| Groups of 5 | 21% / 76% | 86% / 96% | 99% / 96% |
| Quiet (0.5/s) | 100% / 65% | 100% / 2% | 100% / 94% |
| Busy (25/s) | 41% / 93% | 98% / 100% | 99% / 100% |

The trade-off: the default misses more slow ramps and small bursts, in exchange for far fewer false alarms. Reproduce with `python experiments/compare_scaled.py`.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/events` | Send up to 1000 events: `[{"source": "web", "value": 1}]` |
| GET | `/summary` | Totals |
| GET | `/bursts` | Recent bursts |
| WS | `/ws` | Live status |

Interactive docs are at `/docs`.

## Limitations

- Results come from synthetic data; real traffic is messier.
- Clumpiness is simulated simply, as small groups of events. Real logs are untested.
- The default detector misses more small bursts and slow ramps than the unscaled one.
- Detects spikes only, not drops or outages.
- The 60 s window delays the end of a burst by about a minute.
- After an idle start, ordinary traffic can look like a burst.
- No authentication. Keep it off public networks.
- A crash can lose about 5 s of events, and failed burst writes are not retried.
- Settings were tuned on simulated traffic only.

## Next steps

Read real access logs, send alerts and add drop detection.
