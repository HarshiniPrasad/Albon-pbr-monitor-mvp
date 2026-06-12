"""ALBON PBR Remote Monitoring & Control — FastAPI application."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from server.adapters import create_adapter
from server.api import commands, events, status
from server.config import settings
from server.core.broadcast import broadcaster
from server.observability.logging import get_logger, setup_logging
from server.observability.metrics import metrics

setup_logging()
log = get_logger("main")

# Create device adapter
adapter = create_adapter()


async def _sensor_loop() -> None:
    """Background task: read sensors and broadcast via SSE."""
    while True:
        try:
            reading = await adapter.get_sensor_reading()
            await broadcaster.broadcast("telemetry", reading.model_dump_json())
            metrics.sse_events_sent_total += 1
        except Exception as e:
            metrics.adapter_errors_total += 1
            log.error("sensor_read_error", error=str(e))
        await asyncio.sleep(settings.sensor_interval_sec)


async def _heartbeat_loop() -> None:
    """Background task: send heartbeat events for connection-loss detection."""
    while True:
        await asyncio.sleep(settings.heartbeat_interval_sec)
        await broadcaster.broadcast("heartbeat", '{"status": "alive"}')
        metrics.sse_events_sent_total += 1


@asynccontextmanager
async def lifespan(app: FastAPI):
    await adapter.start()
    sensor_task = asyncio.create_task(_sensor_loop())
    heartbeat_task = asyncio.create_task(_heartbeat_loop())
    log.info("server_started", host=settings.host, port=settings.port, adapter=settings.device_adapter)
    yield
    sensor_task.cancel()
    heartbeat_task.cancel()
    await adapter.stop()
    log.info("server_stopped")


app = FastAPI(
    title="ALBON PBR Monitor",
    description="Remote Monitoring & Control for Photobioreactor",
    version="0.1.0",
    lifespan=lifespan,
)

# Register API routes
app.include_router(events.router, prefix="/api/v1")
app.include_router(commands.router, prefix="/api/v1")
app.include_router(status.router, prefix="/api/v1")

# Serve static UI files
app.mount("/", StaticFiles(directory="ui", html=True), name="ui")
