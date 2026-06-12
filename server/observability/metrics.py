"""In-process metrics — simple counters exposed via /metrics endpoint."""

import time
from dataclasses import dataclass, field


@dataclass
class Metrics:
    sse_events_sent_total: int = 0
    commands_received_total: int = 0
    commands_rejected_total: int = 0
    commands_failed_total: int = 0
    adapter_errors_total: int = 0
    _latencies: list[float] = field(default_factory=list)

    def record_latency(self, duration_ms: float) -> None:
        self._latencies.append(duration_ms)
        if len(self._latencies) > 1000:
            self._latencies = self._latencies[-500:]

    @property
    def avg_latency_ms(self) -> float:
        if not self._latencies:
            return 0.0
        return round(sum(self._latencies) / len(self._latencies), 2)

    def to_dict(self, sse_clients: int) -> dict:
        return {
            "sse_clients_connected": sse_clients,
            "sse_events_sent_total": self.sse_events_sent_total,
            "commands_received_total": self.commands_received_total,
            "commands_rejected_total": self.commands_rejected_total,
            "commands_failed_total": self.commands_failed_total,
            "adapter_errors_total": self.adapter_errors_total,
            "command_avg_latency_ms": self.avg_latency_ms,
            "uptime_seconds": round(time.time() - self._start_time, 1),
        }

    def __post_init__(self) -> None:
        self._start_time = time.time()


metrics = Metrics()
