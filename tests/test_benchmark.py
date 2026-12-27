from spikeproof.benchmark import run_pipeline, score
from spikeproof.detector import DetectorConfig
from spikeproof.models import Burst
from spikeproof.simulator import Anomaly, Scenario, generate


def burst(start):
    return Burst(start, start + 10, 1, 1.0, 1.0)


def test_scoring_hits_misses_and_false_alarms():
    truths = (Anomaly(100, 200, 3), Anomaly(500, 600, 3))
    result = score(truths, [burst(120), burst(150), burst(300)])
    assert (result.hits, result.detections, result.truths) == (1, 3, 2)
    assert result.delays == (20,)


def test_pipeline_finds_an_obvious_burst():
    truth = Anomaly(900, 1000, 6)
    scenario = Scenario(duration=1200, anomalies=(truth,))
    bursts = run_pipeline(generate(scenario, 1), 1200, DetectorConfig())
    assert score((truth,), bursts).recall == 1
