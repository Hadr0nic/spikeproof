import time

import pytest
from fastapi.testclient import TestClient

from spikeproof.api import create_app
from spikeproof.storage import Storage


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(str(tmp_path / "test.db"), tick=0.05)) as client:
        yield client


def test_health(client):
    assert client.get("/health").json() == {"ok": True}


def test_accepts_events(client):
    response = client.post("/events", json=[{"source": "a"}, {"source": "b"}])
    assert (response.status_code, response.json()) == (202, {"accepted": 2})


@pytest.mark.parametrize(
    "bad",
    [{"source": " "}, {"source": "a", "value": -1}, {"source": "a", "timestamp": 1e12}],
)
def test_rejects_the_whole_bad_batch(client, bad):
    response = client.post("/events", json=[{"source": "ok"}, bad])
    assert response.status_code == 422
    time.sleep(0.2)
    assert client.get("/summary").json()["total_events"] == 0


def test_rejects_huge_batch(client):
    assert client.post("/events", json=[{"source": "a"}] * 1001).status_code == 413


def test_websocket_sends_status(client):
    client.post("/events", json=[{"source": "a"}])
    with client.websocket_connect("/ws") as ws:
        status = ws.receive_json()
    assert status["rate"] > 0
    assert status["in_burst"] is False


def test_shutdown_saves_buffered_events(tmp_path):
    path = str(tmp_path / "test.db")
    with TestClient(create_app(path, tick=60)) as client:
        client.post("/events", json=[{"source": "a"}])
    storage = Storage(path)
    assert storage.summary().total_events == 1
    storage.close()


def test_serves_dashboard(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Spikeproof" in response.text
