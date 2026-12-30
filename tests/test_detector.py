import pytest

from spikeproof.detector import BurstDetector, DetectorConfig

CONFIG = DetectorConfig(min_samples=5, settle=0, max_duration=20)


def feed(detector, rates, start=0):
    """Feed one sample per second, return the finished bursts."""
    results = [
        detector.update(start + i, rate, 1, rate) for i, rate in enumerate(rates)
    ]
    return [burst for burst in results if burst]


def trained():
    detector = BurstDetector(CONFIG)
    feed(detector, [10] * 10)
    return detector


def test_silent_while_learning():
    detector = BurstDetector(CONFIG)
    feed(detector, [1, 1, 1, 100])
    assert not detector.in_burst


def test_ignores_samples_while_settling():
    detector = BurstDetector(DetectorConfig(min_samples=5, settle=60))
    feed(detector, [1] * 30)
    assert detector.threshold(3) == float("inf")


def test_detects_one_burst():
    [burst] = feed(trained(), [50, 80, 60, 10], start=10)
    assert (burst.start, burst.end) == (10, 13)
    assert (burst.event_count, burst.total_value, burst.peak_rate) == (3, 190, 80)


def test_burst_does_not_raise_its_own_threshold():
    detector = trained()
    before = detector.threshold(3)
    feed(detector, [100] * 5, start=10)
    assert detector.in_burst
    assert detector.threshold(3) == before


def test_hysteresis_prevents_flapping():
    # Start level is 11.5 and end level is 10.5
    bursts = feed(trained(), [20, 11, 20, 11, 10], start=10)
    assert len(bursts) == 1


def test_small_change_on_flat_baseline_is_ignored():
    detector = trained()
    feed(detector, [11], start=10)
    assert not detector.in_burst


def test_lasting_level_shift_becomes_normal():
    detector = trained()
    bursts = feed(detector, [50] * 40, start=10)
    assert len(bursts) == 1
    assert bursts[0].duration == pytest.approx(20)
    assert not detector.in_burst


def test_min_ratio_ignores_unusual_but_small_rises():
    detector = BurstDetector(DetectorConfig(min_samples=5, settle=0, min_ratio=2))
    feed(detector, [10] * 10)
    feed(detector, [19], start=10)
    assert not detector.in_burst
    feed(detector, [25], start=11)
    assert detector.in_burst
