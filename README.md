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

EWMA is the default: it was fastest and had the highest recall, at some cost in precision on daily cycles. Reproduce with `python -m spikeproof.benchmark`.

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
- Headline results assume Poisson traffic. With events in groups of 5 on average, precision fell to 21% and recall to 76% (`experiments/clumpy.py`).
- Detects spikes only, not drops or outages.
- The 60 s window delays the end of a burst by about a minute.
- After an idle start, ordinary traffic can look like a burst.
- No authentication. Keep it off public networks.
- A crash can lose about 5 s of events, and failed burst writes are not retried.
- The best EWMA `start_k` was the lowest value tried, so tuning is incomplete.

## Next steps

Read real access logs, tune EWMA further and add drop detection.
