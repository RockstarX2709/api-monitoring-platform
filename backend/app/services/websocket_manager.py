import asyncio
import logging
from collections import defaultdict
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Manages authenticated per-user WebSocket connections for live observability updates."""

    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, user_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections[user_id].add(websocket)
        logger.debug(f"WebSocket connected for user={user_id} total={self.total_connections}")

    async def disconnect(self, user_id: str, websocket: WebSocket) -> None:
        async with self._lock:
            conns = self._connections.get(user_id)
            if conns:
                conns.discard(websocket)
                if not conns:
                    self._connections.pop(user_id, None)

    @property
    def total_connections(self) -> int:
        return sum(len(conns) for conns in self._connections.values())

    async def send_to_user(self, user_id: str, event_type: str, payload: dict[str, Any]) -> None:
        async with self._lock:
            targets = list(self._connections.get(user_id, set()))

        if not targets:
            return

        message = {"event": event_type, "data": payload}
        stale: list[WebSocket] = []

        for ws in targets:
            try:
                await asyncio.wait_for(ws.send_json(message), timeout=2.0)
            except Exception:
                stale.append(ws)

        if stale:
            async with self._lock:
                conns = self._connections.get(user_id)
                if conns:
                    for ws in stale:
                        conns.discard(ws)
                    if not conns:
                        self._connections.pop(user_id, None)

    async def broadcast_worker_health(self, payload: dict[str, Any]) -> None:
        async with self._lock:
            user_ids = list(self._connections.keys())
        for uid in user_ids:
            await self.send_to_user(uid, "worker_health", payload)


ws_manager = WebSocketManager()
