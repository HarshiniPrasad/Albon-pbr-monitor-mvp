"""Command endpoints — issue and query actuator commands."""

import time

from fastapi import APIRouter, HTTPException

from server.core.broadcast import broadcaster
from server.core.safety import validate_command
from server.models import CommandAck, CommandRequest, CommandStatus, CommandWithId
from server.observability.logging import get_logger
from server.observability.metrics import metrics

router = APIRouter()
log = get_logger("commands")

# In-memory command history (last 100)
_command_history: dict[str, CommandAck] = {}


def _get_adapter():
    """Late import to avoid circular dependency."""
    from server.main import adapter
    return adapter


@router.post("/commands", status_code=202)
async def issue_command(request: CommandRequest) -> CommandAck:
    """Issue an actuator command with validation and safety checks."""
    adapter = _get_adapter()
    metrics.commands_received_total += 1
    start = time.time()

    # Get current state for validation
    current_state = await adapter.get_actuator_state()

    # Safety validation
    error = validate_command(request, current_state)
    if error:
        metrics.commands_rejected_total += 1
        log.warning("command_rejected", target=request.target, reason=error)
        raise HTTPException(status_code=400, detail={"code": "VALIDATION_ERROR", "message": error})

    # Check device connectivity
    if not adapter.is_connected():
        metrics.commands_failed_total += 1
        raise HTTPException(status_code=503, detail={"code": "DEVICE_UNAVAILABLE", "message": "Device adapter not connected"})

    # Build command with ID and timestamp
    command = CommandWithId(**request.model_dump())

    # Execute
    ack = await adapter.execute_command(command)

    # Record metrics
    duration_ms = (time.time() - start) * 1000
    metrics.record_latency(duration_ms)

    if ack.status == CommandStatus.error:
        metrics.commands_failed_total += 1

    # Store in history
    _command_history[command.id] = ack
    if len(_command_history) > 100:
        oldest = next(iter(_command_history))
        del _command_history[oldest]

    # Broadcast state change to all SSE clients
    if ack.status == CommandStatus.accepted:
        state = await adapter.get_actuator_state()
        await broadcaster.broadcast("state_change", state.model_dump_json())

    log.info(
        "command_executed",
        command_id=command.id,
        target=command.target,
        action=command.action,
        status=ack.status.value,
        latency_ms=round(duration_ms, 1),
    )

    return ack


@router.get("/commands/{command_id}")
async def get_command_result(command_id: str) -> CommandAck:
    """Get the result of a previously issued command."""
    if command_id not in _command_history:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Command not found"})
    return _command_history[command_id]
