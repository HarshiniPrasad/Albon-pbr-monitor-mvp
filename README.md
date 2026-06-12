# ALBON PBR — Remote Monitoring & Control MVP

A lightweight IoT stack for monitoring and controlling a photobioreactor via a web browser.

## Quick Start (< 2 minutes)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run
make run
```

Open http://localhost:8000 in your browser. You'll see live sensor data and actuator controls.

## Architecture

- **Server:** FastAPI (Python) — REST commands + SSE telemetry push
- **UI:** Vanilla HTML/JS — zero build step
- **Device Layer:** Simulated adapter (swap for Modbus in production)

See `docs/architecture-comparison.md` for full design documentation.

## Commands

| Command | Description |
|---------|-------------|
| `make run` | Start server with hot-reload |
| `make test` | Run pytest suite |
| `make docker` | Build Docker image |
| `make docker-run` | Run in Docker container |

## API Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/v1/events` | SSE telemetry stream |
| GET | `/api/v1/status` | Full system snapshot |
| POST | `/api/v1/commands` | Issue actuator command |
| GET | `/api/v1/health` | Liveness check |
| GET | `/api/v1/metrics` | Observability metrics |

## Configuration (Environment Variables)

| Variable | Default | Description |
|----------|---------|-------------|
| `ALBON_HOST` | `127.0.0.1` | Server bind address |
| `ALBON_PORT` | `8000` | Server port |
| `ALBON_DEVICE_ADAPTER` | `simulated` | `simulated` or `modbus` |
| `ALBON_API_TOKEN` | `dev-token-change-me` | Bearer auth token |
| `ALBON_DRY_RUN` | `false` | Disable actuator execution |

## Project Structure

```
albon-pbr-mvp/
├── server/
│   ├── main.py           # FastAPI app + background tasks
│   ├── config.py         # Env-var configuration
│   ├── models.py         # Pydantic schemas
│   ├── api/              # Route handlers
│   ├── adapters/         # Device abstraction (simulated, modbus)
│   ├── core/             # Broadcaster, safety rules
│   └── observability/    # Logging, metrics
├── ui/                   # Static web dashboard
├── tests/                # pytest suite
├── docs/                 # Architecture documentation
├── Dockerfile
├── Makefile
└── requirements.txt
```

## Code Style

- Python: PEP 8, type hints on all function signatures
- JS: No framework, vanilla ES6+, `const`/`let` only
- Comments: explain *why*, not *what*
- Max line length: 100 characters

## Deploying to Raspberry Pi

```bash
docker buildx build --platform linux/arm64 -t albon-pbr-mvp .
docker save albon-pbr-mvp | ssh pi@raspberrypi docker load
ssh pi@raspberrypi docker run -d --restart unless-stopped \
    -e ALBON_HOST=0.0.0.0 \
    -e ALBON_DEVICE_ADAPTER=modbus \
    -p 8000:8000 albon-pbr-mvp
```
