from collections import deque

import pytest

from spikeproof.detector import BurstDetector
from spikeproof.detectors import EwmaDetector, MadDetector


@pytest.mark.parametrize("kind", [BurstDetector, EwmaDetector, MadDetector])
def test_flat_data_has_no_spread(kind):
    assert kind()._center_spread(deque([5.0] * 20)) == (5.0, 0.0)


def test_ewma_follows_recent_values():
    values = deque([0.0] * 20 + [10.0] * 20)
    assert EwmaDetector()._center_spread(values)[0] > 5


def test_mad_ignores_an_outlier():
    values = deque([4.0, 5.0, 6.0] * 10 + [1000.0])
    assert MadDetector()._center_spread(values)[0] == 5
