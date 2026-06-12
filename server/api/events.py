"""SSE telemetry stream endpoint."""

from fastapi import APIRouter
from sse_starlette.sse import EventSourceResponse

from server.core.broadcast import broadcaster

router = APIRouter()


@router.get("/events")
async def sse_stream():
    """Server-Sent Events stream for live telemetry, state changes, and heartbeats."""
    return EventSourceResponse(broadcaster.subscribe())
