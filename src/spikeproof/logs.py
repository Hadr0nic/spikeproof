"""Read web access logs and chart them: python -m spikeproof.logs FILE [days]"""

import gzip
import re
import sys
from collections import Counter
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from .models import Event

# Common Log Format, also the start of the default Apache and nginx formats
STAMP = re.compile(r"\[(\d{2}/\w{3}/\d{4}:\d{2}:\d{2}:\d{2} [+-]\d{4})\]")


def parse_time(line: str) -> datetime | None:
    match = STAMP.search(line)
    if not match:
        return None
    try:
        return datetime.strptime(match[1], "%d/%b/%Y:%H:%M:%S %z")
    except ValueError:
        return None


def read_times(lines: Iterable[str]) -> tuple[list[datetime], int]:
    """Request times in order, and how many lines could not be read."""
    times, skipped = [], 0
    for line in lines:
        when = parse_time(line)
        if when:
            times.append(when)
        else:
            skipped += 1
    return sorted(times), skipped


def read_log(path: str) -> tuple[list[datetime], int]:
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="latin-1") as file:
        return read_times(file)


def to_events(times: list[datetime]) -> list[Event]:
    """Only the time is kept, so no host or address is stored."""
    return [Event(t.timestamp(), "log") for t in times]


def day_chart(day: str, per_minute: list[int]) -> str:
    """Requests per minute for one day, as an SVG image."""
    top = max(max(per_minute), 1)
    points = " ".join(
        f"{40 + m},{320 - 280 * n / top:.1f}" for m, n in enumerate(per_minute)
    )
    hours = "".join(
        f'<line x1="{40 + h * 60}" y1="40" x2="{40 + h * 60}" y2="320" stroke="#ddd"/>'
        f'<text x="{40 + h * 60}" y="338" text-anchor="middle">{h:02d}</text>'
        for h in range(25)
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1500 350" '
        'font-family="sans-serif" font-size="12">'
        '<rect width="1500" height="350" fill="white"/>'
        f'<text x="40" y="24">{day}: requests per minute, peak {top}</text>'
        f'{hours}<polyline points="{points}" fill="none" stroke="#14324a"/></svg>'
    )


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("usage: python -m spikeproof.logs FILE [days]")
    times, skipped = read_log(sys.argv[1])
    if not times:
        sys.exit("no timestamps found")
    days = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    print(f"{len(times)} requests, {skipped} lines skipped")
    print(f"from {times[0]} to {times[-1]}")

    counts = Counter((t.date(), t.hour * 60 + t.minute) for t in times)
    folder = Path("charts")
    folder.mkdir(exist_ok=True)
    for day in sorted({date for date, _ in counts})[:days]:
        per_minute = [counts[(day, m)] for m in range(1440)]
        path = folder / f"{day}.svg"
        path.write_text(day_chart(str(day), per_minute))
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
