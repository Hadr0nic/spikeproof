import pytest

from spikeproof.simulator import Anomaly, Scenario, generate, random_anomalies


def test_same_seed_same_traffic():
    scenario = Scenario(duration=60)
    assert generate(scenario, 1) == generate(scenario, 1)
    assert generate(scenario, 1) != generate(scenario, 2)


def test_average_rate_is_close_to_base_rate():
    events = generate(Scenario(duration=2000, base_rate=5), seed=1)
    assert len(events) / 2000 == pytest.approx(5, rel=0.05)


def test_anomaly_adds_traffic():
    scenario = Scenario(duration=200, anomalies=(Anomaly(100, 200, 4),))
    events = generate(scenario, seed=1)
    before = sum(e.timestamp < 100 for e in events)
    assert len(events) - before > 3 * before


def test_ramp_climbs_gradually():
    anomaly = Anomaly(10, 100, multiplier=5, ramp=20)
    assert [anomaly.factor(t) for t in (9, 10, 20, 30, 100)] == [1, 1, 3, 5, 1]


def test_random_anomalies_do_not_overlap():
    anomalies = random_anomalies(seed=3, duration=7200, count=8)
    assert len(anomalies) == 8
    assert anomalies[0].start >= 600
    assert all(a.end < b.start for a, b in zip(anomalies, anomalies[1:]))
    assert anomalies[-1].end <= 7200


def test_rejects_too_many_bursts():
    with pytest.raises(ValueError):
        random_anomalies(seed=1, duration=1000, count=10)
