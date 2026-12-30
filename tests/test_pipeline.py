import pytest

from spikeproof import benchmark, pipeline
from spikeproof.detectors import ScaledEwmaDetector
from spikeproof.models import Event
from spikeproof.pipeline import TICK, Monitor
from spikeproof.simulator import Anomaly, Scenario, generate
from spikeproof.storage import Storage


@pytest.fixture
def monitor():
    storage = Storage(":memory:")
    yield Monitor(storage)
    storage.close()


def test_settings_match_the_benchmark():
    assert (pipeline.WINDOW, pipeline.TICK) == (benchmark.WINDOW, benchmark.TICK)


def test_events_are_saved_on_tick(monitor):
    monitor.ingest(Event(100, "a"), now=100)
    assert monitor.storage.summary().total_events == 0
    status = monitor.tick(105)
    assert monitor.storage.summary().total_events == 1
    assert status.threshold is None


def test_old_events_are_saved_but_not_counted(monitor):
    monitor.ingest(Event(10, "a"), now=1000)
    assert monitor.tick(1000).rate == 0
    assert monitor.storage.summary().total_events == 1


def test_rejects_far_future(monitor):
    with pytest.raises(ValueError):
        monitor.ingest(Event(1000, "a"), now=100)


def test_failed_save_keeps_events(monitor, monkeypatch):
    def fail(events):
        raise OSError("disk full")

    monitor.ingest(Event(100, "a"), now=100)
    with monkeypatch.context() as patch:
        patch.setattr(monitor.storage, "add_events", fail)
        with pytest.raises(OSError):
            monitor.flush()
    monitor.flush()
    assert monitor.storage.summary().total_events == 1


def test_burst_is_detected_and_saved(monitor):
    scenario = Scenario(duration=1200, anomalies=(Anomaly(900, 1000, 6),))
    events = generate(scenario, seed=1)
    i = 0
    for now in range(TICK, 1300, TICK):
        while i < len(events) and events[i].timestamp <= now:
            monitor.ingest(events[i], now)
            i += 1
        monitor.tick(now)
    bursts = monitor.storage.recent_bursts()
    assert any(900 <= b.start <= 1000 for b in bursts)


def test_scaled_detector_uses_the_same_window():
    assert ScaledEwmaDetector.WINDOW == pipeline.WINDOW
