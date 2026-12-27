import sqlite3
from threading import Thread

import pytest

from spikeproof.models import Burst, Event
from spikeproof.storage import Storage, Summary


@pytest.fixture
def storage(tmp_path):
    store = Storage(str(tmp_path / "test.db"))
    yield store
    store.close()


def test_empty_summary(storage):
    assert storage.summary() == Summary(0, 0, 0, 0)


def test_burst_round_trip_newest_first(storage):
    old, new = Burst(10, 20, 5, 7.0, 3.0), Burst(30, 60, 9, 9.0, 8.0)
    storage.add_burst(old)
    storage.add_burst(new)
    assert storage.recent_bursts() == [new, old]
    assert storage.recent_bursts(limit=1) == [new]
    assert storage.summary() == Summary(0, 2, 20, 8)


def test_failed_batch_saves_nothing(storage):
    class Broken:
        timestamp, source, value = 1.0, None, 1.0

    with pytest.raises(sqlite3.IntegrityError):
        storage.add_events([Event(1, "a"), Broken()])
    assert storage.summary().total_events == 0


def test_data_survives_reopening(tmp_path):
    path = str(tmp_path / "test.db")
    first = Storage(path)
    first.add_events([Event(1, "a")])
    first.close()
    second = Storage(path)
    assert second.summary().total_events == 1
    second.close()


def test_writes_from_several_threads(storage):
    def write():
        for i in range(50):
            storage.add_events([Event(i, "thread")])

    threads = [Thread(target=write) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert storage.summary().total_events == 200
