from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select

from app.core.security import decode_access_token
from app.db import database
from app.models.models import User
from app.services.poller import poller
from app.services.websocket_manager import ws_manager

router = APIRouter(tags=["WebSocket Live Stream"])


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(default=""),
):
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    user_id = str(payload["sub"])
    async with database.AsyncSessionLocal() as db:
        user = (
            await db.execute(select(User).where(User.id == user_id))
        ).scalar_one_or_none()
        if not user or not user.is_active:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

    await ws_manager.connect(user_id, websocket)
    try:
        health = poller.get_worker_health()
        await ws_manager.send_to_user(
            user_id,
            "worker_health",
            {
                **health,
                "started_at": health["started_at"].isoformat() if health["started_at"] else None,
                "last_heartbeat_at": health["last_heartbeat_at"].isoformat()
                if health["last_heartbeat_at"]
                else None,
            },
        )
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event": "pong", "data": {}})
    except WebSocketDisconnect:
        await ws_manager.disconnect(user_id, websocket)
    except Exception:
        await ws_manager.disconnect(user_id, websocket)
