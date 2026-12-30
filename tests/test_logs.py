from spikeproof.logs import day_chart, read_times, to_events

LATER = 'b - - [01/Jul/1995:00:00:09 -0400] "GET / HTTP/1.0" 200 1'
FIRST = 'a - - [01/Jul/1995:00:00:01 -0400] "GET / HTTP/1.0" 200 1'


def test_reads_in_time_order_and_counts_bad_lines():
    times, skipped = read_times([LATER, "rubbish", FIRST])
    assert [t.second for t in times] == [1, 9]
    assert skipped == 1


def test_events_use_unix_time():
    times, _ = read_times([FIRST])
    [event] = to_events(times)
    assert event.timestamp == 804571201


def test_chart_names_the_day_and_peak():
    chart = day_chart("1995-07-01", [0, 7] + [0] * 1438)
    assert "1995-07-01: requests per minute, peak 7" in chart
