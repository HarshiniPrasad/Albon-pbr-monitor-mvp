"""Status, health, and metrics endpoints."""

from fastapi import APIRouter

from server.core.broadcast import broadcaster
from server.observability.metrics import metrics

router = APIRouter()


def _get_adapter():
    from server.main import adapter
    return adapter


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/status")
async def system_status():
    """Full system snapshot — sensors + actuators + device status."""
    adapt = _get_adapter()
    sensors = await adapt.get_sensor_reading()
    actuators = await adapt.get_actuator_state()
    return {
        "device_status": "connected" if adapt.is_connected() else "unreachable",
        "sensors": sensors.model_dump(),
        "actuators": actuators.model_dump(),
        "sse_clients": broadcaster.client_count,
    }


@router.get("/metrics")
async def get_metrics():
    return metrics.to_dict(sse_clients=broadcaster.client_count)
