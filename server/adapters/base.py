"""Abstract base class for device adapters."""

from abc import ABC, abstractmethod

from server.models import ActuatorSnapshot, CommandAck, CommandWithId, SensorReading


class DeviceAdapter(ABC):
    """Interface for PBR device communication.

    Implementations:
      - SimulatedAdapter: fake data for development/demo
      - ModbusAdapter: real PLC via Modbus RTU (future)
    """

    @abstractmethod
    async def get_sensor_reading(self) -> SensorReading:
        """Read current sensor values from device."""

    @abstractmethod
    async def get_actuator_state(self) -> ActuatorSnapshot:
        """Get current state of all actuators."""

    @abstractmethod
    async def execute_command(self, command: CommandWithId) -> CommandAck:
        """Execute an actuator command. Returns ack with result."""

    @abstractmethod
    async def start(self) -> None:
        """Initialise connection to device."""

    @abstractmethod
    async def stop(self) -> None:
        """Clean up connection."""

    @abstractmethod
    def is_connected(self) -> bool:
        """Return True if adapter can communicate with device."""
