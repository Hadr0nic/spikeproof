import pytest

from spikeproof.models import Event
from spikeproof.rate import SlidingWindow


def window_with(*timestamps, size=10.0):
    window = SlidingWindow(size)
    for t in timestamps:
        window.add(Event(t, "test", value=2.0))
    return window


def test_empty_window():
    assert SlidingWindow(10).stats(100).rate == 0


def test_counts_and_sums():
    stats = window_with(95, 99).stats(100)
    assert (stats.count, stats.total, stats.rate) == (2, 4.0, 0.4)


def test_event_expires_at_exactly_window_size():
    window = window_with(100)
    assert window.stats(109.9).count == 1
    assert window.stats(110).count == 0


def test_future_event_waits_its_turn():
    window = window_with(105)
    assert window.stats(100).count == 0
    assert window.stats(105).count == 1


def test_out_of_order_events():
    window = window_with(99, 91, 95)
    assert window.stats(100).count == 3
    assert window.stats(102).count == 2


def test_time_cannot_go_backwards():
    window = window_with()
    window.stats(100)
    with pytest.raises(ValueError):
        window.stats(99)


@pytest.mark.parametrize("size", [0, -1])
def test_rejects_bad_size(size):
    with pytest.raises(ValueError):
        SlidingWindow(size)
