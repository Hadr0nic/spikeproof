from spikeproof.benchmark import run_pipeline, score
from spikeproof.detector import DetectorConfig
from spikeproof.detectors import EwmaDetector
from spikeproof.sender import DEMO
from spikeproof.simulator import generate


def test_both_demo_bursts_are_detected():
    events = generate(DEMO, seed=1)
    config = DetectorConfig(start_k=2.0)
    bursts = run_pipeline(events, DEMO.duration, config, EwmaDetector)
    assert score(DEMO.anomalies, bursts).recall == 1
