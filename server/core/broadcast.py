"""SSE event broadcaster — fans out events to all connected clients."""

import asyncio
from typing import AsyncGenerator

from server.config import settings


class Broadcaster:
    """Manages SSE client connections and broadcasts events to all."""

    def __init__(self) -> None:
        self._clients: list[asyncio.Queue] = []
        self._sequence = 0

    @property
    def client_count(self) -> int:
        return len(self._clients)

    async def subscribe(self) -> AsyncGenerator[dict, None]:
        if len(self._clients) >= settings.max_sse_clients:
            yield {"event": "error", "data": '{"error": "max connections reached"}'}
            return

        queue: asyncio.Queue = asyncio.Queue(maxsize=64)
        self._clients.append(queue)
        try:
            while True:
                msg = await queue.get()
                yield msg
        except asyncio.CancelledError:
            pass
        finally:
            self._clients.remove(queue)

    async def broadcast(self, event_type: str, data: str) -> None:
        self._sequence += 1
        message = {"id": str(self._sequence), "event": event_type, "data": data}
        disconnected = []
        for queue in self._clients:
            try:
                queue.put_nowait(message)
            except asyncio.QueueFull:
                disconnected.append(queue)
        for q in disconnected:
            self._clients.remove(q)


broadcaster = Broadcaster()
