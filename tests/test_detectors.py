from collections import deque

import pytest

from spikeproof.detector import BurstDetector
from spikeproof.detectors import EwmaDetector, MadDetector, ScaledEwmaDetector


@pytest.mark.parametrize("kind", [BurstDetector, EwmaDetector, MadDetector])
def test_flat_data_has_no_spread(kind):
    assert kind()._center_spread(deque([5.0] * 20)) == (5.0, 0.0)


def test_ewma_follows_recent_values():
    values = deque([0.0] * 20 + [10.0] * 20)
    assert EwmaDetector()._center_spread(values)[0] > 5


def test_mad_ignores_an_outlier():
    values = deque([4.0, 5.0, 6.0] * 10 + [1000.0])
    assert MadDetector()._center_spread(values)[0] == 5


def test_scaled_floor_grows_with_clumpy_traffic():
    calm, clumpy = ScaledEwmaDetector(), ScaledEwmaDetector()
    for i in range(200):
        calm.update(i * 5, 5.0, 25, 25.0 + 5 * (i % 2))
        clumpy.update(i * 5, 5.0, 25, 25.0 + 30 * (i % 2))
    assert clumpy.threshold(3) > calm.threshold(3)


def test_scaled_floor_grows_with_busier_traffic():
    quiet, busy = ScaledEwmaDetector(), ScaledEwmaDetector()
    for i in range(200):
        quiet.update(i * 5, 1.0, 5, 5.0)
        busy.update(i * 5, 100.0, 500, 500.0)
    assert busy.threshold(3) - 100 > quiet.threshold(3) - 1
