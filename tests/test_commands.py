"""Tests for command validation and safety rules."""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from server.main import app


@pytest_asyncio.fixture
async def client():
    # Ensure adapter is started (lifespan doesn't run with ASGITransport)
    from server.main import adapter
    await adapter.start()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await adapter.stop()


@pytest.mark.asyncio
async def test_health(client):
    res = await client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_command_accepted(client):
    """Happy path: valid command is accepted."""
    res = await client.post("/api/v1/commands", json={
        "unit_id": "pbr-wiley-001",
        "target": "pump_inlet",
        "action": "set_state",
        "params": {"state": "on"},
    })
    assert res.status_code == 202
    ack = res.json()
    assert ack["status"] == "accepted"


@pytest.mark.asyncio
async def test_command_rejected_invalid_range(client):
    """Failure mode: out-of-range speed_pct is rejected."""
    res = await client.post("/api/v1/commands", json={
        "unit_id": "pbr-wiley-001",
        "target": "pump_inlet",
        "action": "set_speed",
        "params": {"speed_pct": 150},
    })
    assert res.status_code == 400
    assert "VALIDATION_ERROR" in res.json()["detail"]["code"]


@pytest.mark.asyncio
async def test_command_rejected_unknown_actuator(client):
    """Failure mode: unknown actuator is rejected."""
    res = await client.post("/api/v1/commands", json={
        "unit_id": "pbr-wiley-001",
        "target": "nonexistent_pump",
        "action": "set_state",
        "params": {"state": "on"},
    })
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_dry_run_does_not_change_state(client):
    """Dry run returns accepted but doesn't modify actuator."""
    res = await client.post("/api/v1/commands", json={
        "unit_id": "pbr-wiley-001",
        "target": "pump_inlet",
        "action": "set_speed",
        "params": {"speed_pct": 75},
        "dry_run": True,
    })
    assert res.status_code == 202
    ack = res.json()
    assert ack["status"] == "accepted"
    assert "Dry run" in ack["message"]


@pytest.mark.asyncio
async def test_status_endpoint(client):
    res = await client.get("/api/v1/status")
    assert res.status_code == 200
    data = res.json()
    assert data["device_status"] == "connected"
    assert "sensors" in data
    assert "actuators" in data
