"""SQLite persistence for events and bursts."""

import sqlite3
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from threading import Lock

from .models import Burst, Event

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    timestamp REAL NOT NULL,
    source TEXT NOT NULL,
    value REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS events_by_time ON events (timestamp);
CREATE TABLE IF NOT EXISTS bursts (
    id INTEGER PRIMARY KEY,
    start REAL NOT NULL,
    end REAL NOT NULL,
    event_count INTEGER NOT NULL,
    total_value REAL NOT NULL,
    peak_rate REAL NOT NULL
);
"""


@dataclass(frozen=True, slots=True)
class Summary:
    total_events: int
    burst_count: int
    avg_burst_duration: float
    max_peak_rate: float


class Storage:
    """One shared connection, guarded by a lock so threads can use it."""

    def __init__(self, path: str = "spikeproof.db") -> None:
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._lock = Lock()
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(SCHEMA)

    def add_events(self, events: Iterable[Event]) -> None:
        """Insert a batch in one transaction: all of it or none."""
        rows = [(e.timestamp, e.source, e.value) for e in events]
        with self._lock, self._db:
            self._db.executemany(
                "INSERT INTO events (timestamp, source, value) VALUES (?, ?, ?)",
                rows,
            )

    def add_burst(self, burst: Burst) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO bursts "
                "(start, end, event_count, total_value, peak_rate) VALUES "
                "(:start, :end, :event_count, :total_value, :peak_rate)",
                asdict(burst),
            )

    def recent_bursts(self, limit: int = 50) -> list[Burst]:
        """Newest first."""
        with self._lock:
            rows = self._db.execute(
                "SELECT start, end, event_count, total_value, peak_rate "
                "FROM bursts ORDER BY start DESC LIMIT ?",
                (max(limit, 0),),
            ).fetchall()
        return [Burst(*row) for row in rows]

    def summary(self) -> Summary:
        """Let the database do the counting."""
        with self._lock:
            row = self._db.execute(
                "SELECT (SELECT COUNT(*) FROM events), COUNT(*), "
                "COALESCE(AVG(end - start), 0), COALESCE(MAX(peak_rate), 0) "
                "FROM bursts"
            ).fetchone()
        return Summary(*row)

    def close(self) -> None:
        self._db.close()
