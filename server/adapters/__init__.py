"""Device adapter factory."""

from server.adapters.base import DeviceAdapter
from server.adapters.simulated import SimulatedAdapter
from server.config import settings


def create_adapter() -> DeviceAdapter:
    if settings.device_adapter == "simulated":
        return SimulatedAdapter()
    raise ValueError(f"Unknown adapter: {settings.device_adapter}")
