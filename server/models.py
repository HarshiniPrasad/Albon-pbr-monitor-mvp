"""Pydantic schemas for the PBR monitoring system."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid4())


# --- Sensor Models ---

class SensorValue(BaseModel):
    value: float
    unit: str
    min: float
    max: float
    alarm: bool = False


class SensorReading(BaseModel):
    id: str = Field(default_factory=new_id)
    unit_id: str
    timestamp: datetime = Field(default_factory=utcnow)
    sensors: dict[str, SensorValue]


# --- Actuator Models ---

class ActuatorState(BaseModel):
    state: str
    allowed_states: list[str]
    speed_pct: float | None = None
    intensity_pct: float | None = None


class ActuatorSnapshot(BaseModel):
    id: str = Field(default_factory=new_id)
    unit_id: str
    timestamp: datetime = Field(default_factory=utcnow)
    actuators: dict[str, ActuatorState]


# --- Command Models ---

class CommandStatus(str, Enum):
    accepted = "accepted"
    rejected = "rejected"
    error = "error"
    timeout = "timeout"


class CommandRequest(BaseModel):
    unit_id: str
    operator: str = "anonymous"
    target: str
    action: str
    params: dict[str, Any] = {}
    dry_run: bool = False


class CommandWithId(CommandRequest):
    id: str = Field(default_factory=new_id)
    timestamp: datetime = Field(default_factory=utcnow)


class CommandAck(BaseModel):
    id: str = Field(default_factory=new_id)
    command_id: str
    unit_id: str
    timestamp: datetime = Field(default_factory=utcnow)
    status: CommandStatus
    previous_state: dict[str, Any] | None = None
    new_state: dict[str, Any] | None = None
    message: str = ""


# --- SSE Event ---

class SSEEvent(BaseModel):
    event_type: str
    sequence: int
    timestamp: datetime = Field(default_factory=utcnow)
    payload: dict[str, Any]


# --- Error ---

class APIError(BaseModel):
    code: str
    message: str
    field: str | None = None
    timestamp: datetime = Field(default_factory=utcnow)
