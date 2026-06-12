# ALBON Photobioreactor — Remote Monitoring & Control MVP

## Design & Architecture Document

---

## 1. Executive Summary

ALBON operates a solar-powered photobioreactor (PBR) at Wiley Park that remediates wastewater using algae. The unit runs unattended outdoors and requires continuous monitoring of pH, dissolved oxygen, temperature, and turbidity to keep the algae alive and productive.

Today, there is **no software layer** above the Siemens LOGO! PLC. Operators must be physically present to observe system state and issue commands. There is no remote monitoring, no data logging, and no web interface.

This document defines the architecture for a **lightweight, modular IoT software stack** that reads sensors, issues commands to actuators, and presents live system status to operators via a web interface — all running on a single developer laptop for demonstration, with a clear deployment path to a Raspberry Pi at the Wiley Park site.

---

## 2. Problem Statement

### 2.1 Current State

- Siemens LOGO! PLC runs deterministic safety logic at the hardware level
- No web-accessible interface
- No remote monitoring capability
- No structured data logging
- Operators must be on-site to observe and intervene

### 2.2 What We Need

A system that:
- Streams live sensor data (pH, DO, temp, turbidity) to operators in a browser
- Allows operators to control actuators (pumps, valves, LEDs) remotely with safety guardrails
- Detects connection loss and fails safe (never leaves actuators in an unsafe state)
- Runs on a laptop today, deploys to a Raspberry Pi on-site next month
- Is simple enough for a small team to maintain without dedicated DevOps

### 2.3 Design Boundaries

- Software runs **on top of** the existing PLC — does not modify PLC ladder logic
- Local-LAN deployment only (WAN/cloud is documented as a hardening path, not MVP scope)
- Must be demonstrable **without physical PLC hardware** (dry-run / simulated mode)

---

## 3. What We're Building

### 3.1 System Overview

A 3-tier architecture running on a single machine:

```
┌─────────────────────────────────────────────────────────┐
│                    Developer Laptop                       │
│                                                           │
│  ┌───────────────┐    ┌────────────────┐    ┌─────────┐ │
│  │   Simulated   │    │    FastAPI      │    │ Browser │ │
│  │   Device      │───▶│    Server       │───▶│   UI    │ │
│  │   Adapter     │    │   (REST + SSE)  │SSE │         │ │
│  │   (Python)    │◀───│   Port 8000     │◀───│         │ │
│  └───────────────┘cmd └────────────────┘REST└─────────┘ │
│                              │                            │
│                       ┌──────┴───────┐                    │
│                       │  JSON Lines  │                    │
│                       │  File Store  │                    │
│                       └──────────────┘                    │
└─────────────────────────────────────────────────────────┘
```

### 3.2 Tier Descriptions

| Tier | Role | Runs As |
|------|------|---------|
| **Device Adapter** | Simulates (or proxies) sensors and actuators. Swappable for a real Modbus PLC adapter. | Python module within the server process |
| **API Server** | Exposes SSE stream for telemetry, REST endpoints for commands. Validates input, enforces safety, logs everything. | FastAPI + Uvicorn on port 8000 |
| **Web UI** | Displays live telemetry, provides actuator controls, handles connection loss. | Static HTML/JS/CSS served by the API server |

### 3.3 Site Deployment (Future — Wiley Park)

```
┌──────────────┐        ┌────────────────────────┐        ┌──────────┐
│  Siemens     │        │     Raspberry Pi        │        │ Operator │
│  LOGO! PLC   │◀──────▶│                        │        │ Laptop / │
│              │ serial  │  ┌──────────────────┐  │  WiFi  │ Tablet   │
│  (Modbus)    │         │  │ Docker Container │  │◀──────▶│          │
│              │         │  │ FastAPI + Modbus  │  │  LAN   │ Browser  │
└──────────────┘        │  │ Adapter           │  │        └──────────┘
                        │  └──────────────────┘  │
                        │  Volumes: /data, /logs  │
                        └────────────────────────┘
```

Same codebase, same Docker image. Only difference: environment variable swaps `SimulatedAdapter` → `ModbusAdapter` and binds to `0.0.0.0` instead of `127.0.0.1`.

---

## 4. Architectural Design

### 4.1 Compute

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Language | **Python 3.11+** | Async-native, runs on Raspberry Pi OS Bookworm, no compiled extensions needed |
| Server framework | **FastAPI** | Native async, auto-generated OpenAPI docs, Pydantic validation built-in |
| ASGI server | **Uvicorn** | Production-grade, single-process, low memory footprint |
| Concurrency model | **asyncio (single-threaded event loop)** | No shared-state bugs, sufficient for <10 operators + 6 sensors at 1Hz |
| Containerisation | **Docker** | Reproducible builds, multi-arch (amd64 + arm64), single-command deploy |

### 4.2 Communication

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Telemetry push | **SSE (Server-Sent Events)** | One-way push over plain HTTP, auto-reconnect, no special proxy config |
| Command/control | **REST (POST)** | Explicit request-response, HTTP status codes as acknowledgement |
| Wire format | **JSON** | Human-readable, universal, no serialisation library needed |
| Binding | **127.0.0.1:8000** (default) | Localhost-only by default — WAN exposure is opt-in |

### 4.3 Storage

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Data model | **Document-oriented (JSON)** | One-to-many relationships (unit→sensors), schema-flexible, no migrations |
| Persistence | **JSON Lines files** (`data/*.jsonl`) | Append-only, no database server, trivial on a Raspberry Pi |
| Current state | **In-memory** (rebuilt from adapter on startup) | Fast reads, no stale state after restart |
| Retention | 30 days readings, 90 days commands, 14 days logs | Daily file rotation, cron deletes oldest |

### 4.4 Observability

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Logging | **structlog** (JSON Lines to stdout + file) | Structured, grep-able, timestamp + level + context in every line |
| Metrics | **In-process counters** exposed via `GET /metrics` | No Prometheus/Grafana required; add later with zero code change |
| Alerting | **SSE alarm events** to UI | Operator sees device faults immediately in the browser |

### 4.5 Security

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Auth (MVP) | **Bearer token** via env var | Simple, sufficient for LAN |
| Auth (production) | **OAuth2/JWT** via Keycloak | Upgradeable without rearchitecting |
| Transport (MVP) | **HTTP** (LAN only) | Acceptable risk on isolated network |
| Transport (production) | **TLS** via reverse proxy (Caddy) | Let's Encrypt, auto-renewal |
| Role separation | **viewer / operator** via token claim | Server-side enforcement |

### 4.6 UI

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Framework | **Vanilla HTML + CSS + JS** | Zero build step, no Node.js, no npm, works on any browser |
| SSE client | **Browser EventSource API** | Native, 6 lines of code |
| REST client | **Browser fetch API** | Native, no library needed |
| Served by | **FastAPI static files** | Same origin = no CORS issues |

---

## 5. Architecture Alternatives Evaluation

### 5.1 Dismissed: REST + Polling

REST polling (client hitting GET endpoints on a timer) is rejected outright:

- **Latency:** Up to 1s stale data at 1s polling intervals; faster polling floods the server
- **Resource waste:** Full HTTP cycle per poll regardless of whether data changed. Unacceptable on a Raspberry Pi.
- **No built-in connection-loss detection:** Can't distinguish "no new data" from "server unreachable"
- **Scalability:** N operators × M sensors × poll frequency = unsustainable request load

Not evaluated further.

### 5.2 Evaluated: SSE + REST vs WebSocket + REST

#### Communication Pattern

| Direction | Frequency | Pattern |
|-----------|-----------|---------|
| Server → Browser (telemetry) | High (1–2 Hz per sensor) | One-way push |
| Browser → Server (commands) | Low (operator-initiated) | Request-response |

The system is **95% downstream push, 5% upstream commands.**

#### Comparison Matrix

| Criterion | SSE + REST | WebSocket + REST |
|-----------|-----------|-----------------|
| **Simplicity** | ✅ Plain HTTP `text/event-stream`. Server yields text lines. No frame encoding, no handshake protocol. | ⚠️ HTTP upgrade handshake, binary frames, ping/pong keepalive, open/close/error handlers. |
| **Safety** | ✅ Observation (SSE) and control (REST) are independent channels. Dropped SSE cannot corrupt a command. Each command gets explicit HTTP status. | ⚠️ Single connection failure can affect both channels if multiplexed. |
| **Latency** | ✅ Sub-100ms on LAN. Push on change. | ✅ Sub-100ms on LAN. Equivalent. |
| **Reconnection** | ✅ Built-in auto-reconnect with `Last-Event-ID`. Browser handles it. | ⚠️ Manual reconnection logic + state reconciliation. |
| **Portability** | ✅ Works through any HTTP proxy/firewall. `curl`-debuggable. | ⚠️ Can be blocked by proxies. Needs WebSocket-aware reverse proxy. |
| **Scalability** | ✅ Lightweight long-lived HTTP response per client. | ⚠️ Same profile but more server-side lifecycle code. |
| **Debugging on-site** | ✅ `curl -N http://host:8000/events` → raw data | ⚠️ Needs wscat or browser DevTools inspector. |

### 5.3 Recommendation

**✅ SSE + REST is selected.**

| Reason | Detail |
|--------|--------|
| Matches the data flow | One-way push + request-response. No bidirectional needed. |
| Auto-reconnect for free | Critical for intermittent WiFi at Wiley Park. |
| Safer command path | REST POST with HTTP status codes > multiplexing over a socket. |
| Fewer failure modes | Less code on a Raspberry Pi running unattended outdoors. |
| Debuggable on-site | curl the endpoint, see the data. |

**When would WebSocket be needed?** Only if the server needed to push commands *to* the browser (e.g., remote lock-out by another operator). Not required in this brief. Can be added later as a separate channel.

---

## 6. Data Model

### 6.1 Design Philosophy

Document-oriented JSON — supports one-to-many relationships without schema migrations:

- One PBR unit → many sensors
- One PBR unit → many actuators  
- One sensor → many readings over time
- One command → one acknowledgement

Adding a sensor = adding a key. No migration, no downtime.

### 6.2 Core Documents

#### Sensor Reading

```json
{
  "id": "reading-uuid-v4",
  "unit_id": "pbr-wiley-001",
  "timestamp": "2026-06-12T06:30:00.000Z",
  "sensors": {
    "ph": { "value": 7.2, "unit": "pH", "min": 0, "max": 14 },
    "dissolved_oxygen": { "value": 6.8, "unit": "mg/L", "min": 0, "max": 20 },
    "temperature": { "value": 24.5, "unit": "°C", "min": -10, "max": 60 },
    "turbidity": { "value": 120, "unit": "NTU", "min": 0, "max": 1000 }
  }
}
```

#### Actuator State

```json
{
  "id": "state-uuid-v4",
  "unit_id": "pbr-wiley-001",
  "timestamp": "2026-06-12T06:30:00.000Z",
  "actuators": {
    "pump_inlet": { "state": "on", "speed_pct": 75, "allowed_states": ["on", "off"] },
    "pump_outlet": { "state": "off", "speed_pct": 0, "allowed_states": ["on", "off"] },
    "valve_drain": { "state": "closed", "allowed_states": ["open", "closed"] },
    "led_array": { "state": "on", "intensity_pct": 100, "allowed_states": ["on", "off"] }
  }
}
```

#### Command Request

```json
{
  "id": "cmd-uuid-v4",
  "unit_id": "pbr-wiley-001",
  "timestamp": "2026-06-12T06:31:00.000Z",
  "operator": "operator-01",
  "target": "pump_inlet",
  "action": "set_speed",
  "params": { "speed_pct": 50 },
  "dry_run": false
}
```

#### Command Acknowledgement

```json
{
  "id": "ack-uuid-v4",
  "command_id": "cmd-uuid-v4",
  "unit_id": "pbr-wiley-001",
  "timestamp": "2026-06-12T06:31:00.050Z",
  "status": "accepted",
  "previous_state": { "state": "on", "speed_pct": 75 },
  "new_state": { "state": "on", "speed_pct": 50 },
  "message": "Pump inlet speed set to 50%"
}
```

Status values: `accepted` | `rejected` | `error` | `timeout`

#### SSE Event Envelope

```json
{
  "event_type": "telemetry",
  "sequence": 14823,
  "timestamp": "2026-06-12T06:30:00.000Z",
  "payload": {}
}
```

Event types: `telemetry` | `state_change` | `alarm` | `heartbeat` | `command_ack`

---

## 7. API Specification

Base URL: `http://127.0.0.1:8000/api/v1`

### 7.1 Endpoints

| Method | Path | Purpose | Auth | Response |
|--------|------|---------|------|----------|
| GET | `/events` | SSE telemetry stream | Token | `text/event-stream` |
| GET | `/status` | Full system snapshot | Token | 200 + state document |
| POST | `/commands` | Issue actuator command | Token + role:operator | 202 + ack document |
| GET | `/commands/{id}` | Poll command result | Token | 200 + ack document |
| GET | `/health` | Server liveness | None | 200 `{"status": "ok"}` |
| GET | `/metrics` | Observability counters | None | 200 + metrics JSON |

### 7.2 Error Model

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "speed_pct must be between 0 and 100",
    "field": "params.speed_pct",
    "timestamp": "2026-06-12T06:31:00.000Z"
  }
}
```

| HTTP Status | Code | Meaning |
|-------------|------|---------|
| 400 | `VALIDATION_ERROR` | Input failed range/type check |
| 401 | `AUTH_REQUIRED` | Missing or invalid token |
| 403 | `INSUFFICIENT_ROLE` | Viewer attempting a command |
| 404 | `NOT_FOUND` | Unknown actuator or command ID |
| 409 | `CONFLICT` | Command conflicts with current state |
| 503 | `DEVICE_UNAVAILABLE` | Adapter cannot reach hardware |

### 7.3 Latency Targets

| Metric | Target | Expected (LAN) |
|--------|--------|----------------|
| Sensor reading → UI display | < 200ms | ~50ms |
| Heartbeat interval | 2000ms | Exact |
| Stale data detection | < 4000ms | 2 missed heartbeats |
| Command → acknowledgement | < 500ms | ~80ms (simulated) |
| Reconnection after drop | < 3000ms | ~1500ms (EventSource auto-retry) |

---

## 8. Safety & Fail-Safe Design

### 8.1 Command Flow

```
Operator clicks → UI confirmation dialog → POST /commands
  → Server validates (type, range, conflicts)
    → Device adapter executes
      → Adapter returns result
    → Server builds ack document
  → HTTP 202 + ack returned to UI
  → SSE broadcasts state_change to all connected clients
```

### 8.2 Connection Loss Behaviour

| Event | System Response |
|-------|----------------|
| SSE stream drops (missed heartbeat) | UI shows "CONNECTION LOST" banner, disables all controls, timestamps last known data |
| SSE reconnects | UI sends `GET /status` to re-confirm full state before re-enabling controls |
| Server loses device adapter | Sets `device_status: unreachable`, SSE broadcasts alarm, rejects all commands (503) |
| Server process crashes | Actuators hold last state (PLC is independent). On restart, server queries adapter for current state. |

### 8.3 Safety Rules (server-enforced)

- Out-of-range setpoints → 400 rejected before reaching device
- Conflicting commands → 409 (e.g., pump ON while drain valve OPEN)
- Command timeout (5s) → marked `timeout`, alarm raised
- Dry-run mode → validates and returns what *would* happen, without executing

---

## 9. Engineering Considerations

### 9.1 Module Architecture

```
albon-pbr-mvp/
├── server/
│   ├── main.py              # FastAPI app entry point
│   ├── config.py            # Environment-variable configuration
│   ├── models.py            # Pydantic schemas
│   ├── api/
│   │   ├── commands.py      # POST /commands, GET /commands/{id}
│   │   ├── events.py        # GET /events (SSE)
│   │   └── status.py        # GET /status, /health, /metrics
│   ├── adapters/
│   │   ├── base.py          # Abstract base class
│   │   ├── simulated.py     # Fake sensors + actuators
│   │   └── modbus.py        # Real PLC (future)
│   ├── core/
│   │   ├── state.py         # In-memory state manager
│   │   ├── safety.py        # Validation, conflict detection
│   │   └── broadcast.py     # SSE fan-out to N clients
│   └── observability/
│       ├── logging.py       # structlog setup
│       └── metrics.py       # In-process counters
├── ui/
│   ├── index.html           # Dashboard
│   ├── style.css
│   └── app.js               # EventSource + fetch logic
├── tests/
│   ├── test_commands.py
│   ├── test_adapter.py
│   └── test_safety.py
├── Dockerfile
├── Makefile
├── requirements.txt
└── README.md
```

### 9.2 Concurrency

| Concern | Solution |
|---------|----------|
| SSE to N clients | `asyncio.Queue` per client; broadcaster pushes to all |
| Sensor reading loop | asyncio background task at 1Hz |
| Simultaneous commands | Each REST request is an independent coroutine |
| Race condition (2 operators, same actuator) | `asyncio.Lock` per actuator; second gets 409 Conflict |

Single-threaded asyncio — no threads, no shared-state bugs. Sufficient for <10 operators and 6 sensors.

### 9.3 State Management

| Concern | Solution |
|---------|----------|
| Current state | In-memory dict; authoritative source is device adapter |
| Server restart | Calls `adapter.get_current_state()` on startup — no stale memory |
| Unsolicited PLC state change | Adapter polling detects drift, emits `state_change` via SSE |
| Multi-operator consistency | All changes broadcast via SSE to all clients |

### 9.4 Error Propagation (Device → UI)

| Device Error | Server Action | UI Display |
|-------------|---------------|------------|
| Sensor read timeout | Log warning, emit alarm event | Sensor card: "⚠️ STALE" + last value + timestamp |
| Value out of expected range | Emit reading with `alarm: true` | Sensor card highlights red |
| Lost PLC connection | Set unreachable, reject commands (503), emit alarm | Full-screen overlay: "DEVICE UNREACHABLE" |
| Command fails at PLC | Return ack `status: error` with PLC error code | Toast: "Command failed: [reason]" |

### 9.5 Portability

| Constraint | Solution |
|-----------|----------|
| Python 3.11+ | Available on Raspberry Pi OS Bookworm via apt |
| No compiled C extensions | All deps are pure Python |
| No Node.js / npm | Vanilla JS UI |
| No database server | JSON Lines files |
| ARM64 | Docker multi-arch build |
| 2GB RAM Pi 4 | Single uvicorn worker, <50MB RSS |

---

## 10. Observability

### 10.1 Logging Format

JSON Lines to stdout (captured by Docker) and optionally to file:

```json
{
  "timestamp": "2026-06-12T06:30:00.123Z",
  "level": "info",
  "event": "command_received",
  "operator": "operator-01",
  "target": "pump_inlet",
  "action": "set_speed",
  "request_id": "req-uuid-v4"
}
```

### 10.2 Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `sse_clients_connected` | Gauge | Active SSE connections |
| `sse_events_sent_total` | Counter | Total events pushed |
| `commands_received_total` | Counter | Commands submitted |
| `commands_rejected_total` | Counter | Rejected by validation |
| `commands_failed_total` | Counter | Failed at device layer |
| `adapter_read_latency_ms` | Histogram | Sensor read time |
| `command_round_trip_ms` | Histogram | Command to ack time |
| `adapter_errors_total` | Counter | Device adapter failures |

Exposed via `GET /api/v1/metrics` as JSON.

### 10.3 Troubleshooting Checklist

#### Failure 1: UI shows "CONNECTION LOST" but server is running

1. `curl http://<host>:8000/api/v1/health` — server alive?
2. `curl -N http://<host>:8000/api/v1/events` — SSE streaming?
3. Check network (WiFi drop, IP change)
4. Check server logs for `sse_client_disconnected`
5. Restart browser / clear EventSource

#### Failure 2: Commands return 503 "DEVICE_UNAVAILABLE"

1. Check logs for `adapter_connection_lost`
2. Verify physical connection (USB/serial cable)
3. `curl http://<host>:8000/api/v1/status` → check `device_status`
4. Restart server (re-initialises adapter)
5. Verify Modbus slave address + baud rate in config

#### Failure 3: Sensor data not updating

1. `curl -N http://<host>:8000/api/v1/events` — events flowing?
2. Check logs for `sensor_read_timeout`
3. Verify background task running (look for `sensor_cycle_complete` logs)
4. Check physical sensors (disconnected, fouled)
5. In simulated mode: check for Python tracebacks

---

## 11. Security

### 11.1 Threat Model (Local-LAN)

| Threat | Risk | Mitigation |
|--------|------|------------|
| Unauthorised command from LAN device | Medium | Bearer token on all command endpoints |
| Eavesdropping | Low (LAN) | Acceptable for MVP; TLS for production |
| Replay attack | Low | UUID command IDs; server rejects duplicates |
| Connection flooding | Low | Max SSE connections limit (default 20) |
| Physical access to Pi | Medium | Disk encryption, locked enclosure, no SSH password |

### 11.2 WAN Hardening Plan

| Layer | Action |
|-------|--------|
| Transport | TLS via Caddy reverse proxy + Let's Encrypt |
| Auth | OAuth2/OIDC via Keycloak |
| Authorisation | JWT with role claims, server-side enforcement |
| Network | Only port 443 exposed; SSH via WireGuard VPN |
| Rate limiting | 10 commands/min per operator |
| Secrets | Docker secrets, not in code |
| Audit | All commands logged with identity + outcome |

---

## 12. Cost — Bill of Materials

### Software (all open source, $0)

| Library | Purpose | License |
|---------|---------|---------|
| FastAPI + Uvicorn | Server | MIT |
| Pydantic v2 | Validation | MIT |
| structlog | Logging | MIT/Apache |
| sse-starlette | SSE | BSD |
| Docker | Container | Apache 2.0 |
| pytest + httpx | Testing | MIT |

### Hardware (one-time, site deployment)

| Item | Est. Cost (AUD) |
|------|-----------------|
| Raspberry Pi 4 (4GB) | $100 |
| 32GB microSD | $15 |
| USB-to-RS485 adapter (Modbus) | $25 |
| Weatherproof enclosure (IP65) | $50 |
| PoE splitter / USB-C power | $30 |
| **Total hardware** | **~$220** |

### Hosting (future cloud, if needed)

| Service | Est. Monthly (AUD) |
|---------|-------------------|
| AWS IoT Core (MQTT bridge) | ~$1 |
| S3 (data archival) | ~$0.50 |
| EC2 t4g.micro (cloud dashboard) | ~$8 |
| **Total monthly ops** | **< $10** |

---

## 13. Dependencies

### Full `requirements.txt`

```
fastapi==0.111.0
uvicorn==0.30.1
pydantic==2.7.0
pydantic-settings==2.3.0
sse-starlette==2.1.0
structlog==24.2.0
httpx==0.27.0
pytest==8.2.0
pytest-asyncio==0.23.7
```

**9 total dependencies.** All pure Python, all run on ARM64 Raspberry Pi.

### What We're NOT Using

| Avoided | Why |
|---------|-----|
| React / Vue / Angular | Build step + Node.js — unnecessary for 1 dashboard |
| PostgreSQL / MongoDB | Running DB server — overkill; JSON Lines sufficient |
| Prometheus / Grafana | Extra services — just `/metrics` JSON endpoint |
| Celery / Redis | Job queue — asyncio handles everything |
| MQTT broker | Extra service — SSE is simpler for single-server |
| WebSocket | Bidirectional not needed — SSE + REST covers the pattern |

---

## 14. Summary of Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| AD-1 | SSE for telemetry | One-way push; auto-reconnect; pure HTTP; curl-debuggable |
| AD-2 | REST for commands | Request-response; explicit ack; stateless |
| AD-3 | Document model (JSON) | One-to-many; schema-flexible; no DB |
| AD-4 | FastAPI + Python 3.11 | Async-native; Pi-compatible; Pydantic built-in |
| AD-5 | Vanilla JS UI | Zero build step; no Node.js; any browser |
| AD-6 | Localhost-only default | Secure by default; WAN opt-in |
| AD-7 | Adapter pattern | Swap simulated ↔ real PLC; no API/UI changes |
| AD-8 | Docker | Same image laptop ↔ Pi; one-command deploy |
| AD-9 | asyncio single-thread | No shared-state bugs; sufficient scale |
| AD-10 | JSON Lines storage | No DB dependency; append-only; trivial rotation |
| AD-11 | Bearer token → OAuth2 | Progressive security; upgradeable |
| AD-12 | In-process metrics | Zero infra dependency; Prometheus-ready later |
