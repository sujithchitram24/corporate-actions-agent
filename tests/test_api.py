import pytest
from ca_agent.parsing import RuleParser
from ca_agent.registry import InMemoryRegistry
from fastapi.testclient import TestClient

from api.app import create_app
from tests.conftest import DIVIDEND


@pytest.fixture
def client():
    with TestClient(create_app(registry=InMemoryRegistry(), parser=RuleParser())) as c:
        yield c


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_full_review_flow(client):
    run = client.post("/api/runs", json={"notice_text": DIVIDEND})
    assert run.status_code == 201
    body = run.json()
    assert body["status"] == "awaiting_approval"
    assert body["summary"]["total_cash"] == "1703.40"  # 4,008 shares x $0.425
    assert len(body["entitlements"]) == 5

    done = client.post(f"/api/runs/{body['run_id']}/decision", json={"approved": True, "reviewer": "ops"})
    assert done.json()["status"] == "approved"
    assert done.json()["communication"].startswith("Notice to holders of Maple Leaf Rail Corp.")


def test_cannot_decide_twice(client):
    run_id = client.post("/api/runs", json={"notice_text": DIVIDEND}).json()["run_id"]
    client.post(f"/api/runs/{run_id}/decision", json={"approved": False, "reviewer": "ops"})
    again = client.post(f"/api/runs/{run_id}/decision", json={"approved": True, "reviewer": "ops"})
    assert again.status_code == 409


def test_unknown_run_is_404(client):
    assert client.get("/api/runs/nope").status_code == 404


@pytest.mark.parametrize("payload", [{}, {"notice_text": "too short"}, {"notice_text": "x" * 20_001}])
def test_rejects_invalid_notice_payloads(client, payload):
    assert client.post("/api/runs", json=payload).status_code == 422


def test_rejects_decision_without_reviewer(client):
    run_id = client.post("/api/runs", json={"notice_text": DIVIDEND}).json()["run_id"]
    assert client.post(f"/api/runs/{run_id}/decision", json={"approved": True, "reviewer": ""}).status_code == 422
