"""Simulated device adapter — generates fake sensor data and handles actuator commands."""

import asyncio
import random

from server.adapters.base import DeviceAdapter
from server.config import settings
from server.models import (
    ActuatorSnapshot,
    ActuatorState,
    CommandAck,
    CommandStatus,
    CommandWithId,
    SensorReading,
    SensorValue,
    new_id,
    utcnow,
)

# Realistic base values and drift ranges for sensors
SENSOR_CONFIG = {
    "ph": {"base": 7.2, "drift": 0.3, "unit": "pH", "min": 0, "max": 14},
    "dissolved_oxygen": {"base": 6.8, "drift": 0.5, "unit": "mg/L", "min": 0, "max": 20},
    "temperature": {"base": 24.5, "drift": 1.5, "unit": "°C", "min": -10, "max": 60},
    "turbidity": {"base": 120, "drift": 15, "unit": "NTU", "min": 0, "max": 1000},
}

# Initial actuator configuration
DEFAULT_ACTUATORS = {
    "pump_inlet": {"state": "off", "speed_pct": 0, "allowed_states": ["on", "off"]},
    "pump_outlet": {"state": "off", "speed_pct": 0, "allowed_states": ["on", "off"]},
    "valve_drain": {"state": "closed", "allowed_states": ["open", "closed"]},
    "led_array": {"state": "off", "intensity_pct": 0, "allowed_states": ["on", "off"]},
}


class SimulatedAdapter(DeviceAdapter):
    """Generates realistic sensor data with random drift and handles actuator state."""

    def __init__(self) -> None:
        self._connected = False
        self._actuators: dict[str, dict] = {}
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        self._actuators = {k: dict(v) for k, v in DEFAULT_ACTUATORS.items()}
        self._connected = True

    async def stop(self) -> None:
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected

    async def get_sensor_reading(self) -> SensorReading:
        sensors = {}
        for name, cfg in SENSOR_CONFIG.items():
            value = cfg["base"] + random.uniform(-cfg["drift"], cfg["drift"])
            value = round(max(cfg["min"], min(cfg["max"], value)), 2)
            sensors[name] = SensorValue(
                value=value,
                unit=cfg["unit"],
                min=cfg["min"],
                max=cfg["max"],
                alarm=False,
            )
        return SensorReading(unit_id=settings.unit_id, sensors=sensors)

    async def get_actuator_state(self) -> ActuatorSnapshot:
        async with self._lock:
            actuators = {
                name: ActuatorState(**data) for name, data in self._actuators.items()
            }
        return ActuatorSnapshot(unit_id=settings.unit_id, actuators=actuators)

    async def execute_command(self, command: CommandWithId) -> CommandAck:
        async with self._lock:
            if command.target not in self._actuators:
                return CommandAck(
                    command_id=command.id,
                    unit_id=command.unit_id,
                    status=CommandStatus.rejected,
                    message=f"Unknown actuator: {command.target}",
                )

            actuator = self._actuators[command.target]
            previous = dict(actuator)

            if command.dry_run:
                return CommandAck(
                    command_id=command.id,
                    unit_id=command.unit_id,
                    status=CommandStatus.accepted,
                    previous_state=previous,
                    new_state=previous,
                    message="Dry run — no changes applied",
                )

            # Apply command
            if command.action == "set_state":
                new_state = command.params.get("state")
                if new_state not in actuator["allowed_states"]:
                    return CommandAck(
                        command_id=command.id,
                        unit_id=command.unit_id,
                        status=CommandStatus.rejected,
                        previous_state=previous,
                        message=f"Invalid state '{new_state}'. Allowed: {actuator['allowed_states']}",
                    )
                actuator["state"] = new_state

            elif command.action == "set_speed":
                speed = command.params.get("speed_pct")
                if speed is None or not (0 <= speed <= 100):
                    return CommandAck(
                        command_id=command.id,
                        unit_id=command.unit_id,
                        status=CommandStatus.rejected,
                        previous_state=previous,
                        message="speed_pct must be between 0 and 100",
                    )
                actuator["speed_pct"] = speed
                if speed > 0:
                    actuator["state"] = "on"

            elif command.action == "set_intensity":
                intensity = command.params.get("intensity_pct")
                if intensity is None or not (0 <= intensity <= 100):
                    return CommandAck(
                        command_id=command.id,
                        unit_id=command.unit_id,
                        status=CommandStatus.rejected,
                        previous_state=previous,
                        message="intensity_pct must be between 0 and 100",
                    )
                actuator["intensity_pct"] = intensity
                if intensity > 0:
                    actuator["state"] = "on"

            else:
                return CommandAck(
                    command_id=command.id,
                    unit_id=command.unit_id,
                    status=CommandStatus.rejected,
                    previous_state=previous,
                    message=f"Unknown action: {command.action}",
                )

            # Simulate hardware delay
            await asyncio.sleep(0.05)

            return CommandAck(
                command_id=command.id,
                unit_id=command.unit_id,
                status=CommandStatus.accepted,
                previous_state=previous,
                new_state=dict(actuator),
                message=f"{command.target}: {command.action} applied",
            )
