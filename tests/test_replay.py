from datetime import timedelta, timezone

from spikeproof.replay import read_labels


def test_labels_use_the_log_time_zone(tmp_path):
    path = tmp_path / "labels.csv"
    path.write_text("date,start,end\n1995-07-01,00:00,00:05\n")
    zone = timezone(timedelta(hours=-4))
    assert read_labels(str(path), zone) == [(804571200, 804571500)]
