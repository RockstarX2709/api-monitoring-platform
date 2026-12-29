import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
import pytest

from app.core.config import settings
from app.main import app


class _OkHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b'{"ok": true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


def test_websocket_rejects_unauthenticated():
    with TestClient(app) as tc:
        with pytest.raises(WebSocketDisconnect):
            with tc.websocket_connect("/api/v1/ws?token=invalid.jwt.token"):
                pass


def test_websocket_receives_worker_health_and_check_events(monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_MONITORING_URLS", True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), _OkHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        with TestClient(app) as tc:
            reg = tc.post(
                "/api/v1/auth/register",
                json={"email": "wsuser@test.io", "password": "StrongPassword123"},
            )
            assert reg.status_code == 201
            token = reg.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            ep_resp = tc.post(
                "/api/v1/endpoints",
                json={
                    "name": "WS Test Endpoint",
                    "url": f"http://127.0.0.1:{port}/ok",
                    "http_method": "GET",
                    "expected_status_code": 200,
                    "check_interval_seconds": 60,
                    "timeout_seconds": 5.0,
                },
                headers=headers,
            )
            assert ep_resp.status_code == 201
            ep_id = ep_resp.json()["id"]

            with tc.websocket_connect(f"/api/v1/ws?token={token}") as ws:
                initial = ws.receive_json()
                assert initial["event"] == "worker_health"

                ws.send_text("ping")
                pong = ws.receive_json()
                assert pong["event"] == "pong"

                chk = tc.post(f"/api/v1/endpoints/{ep_id}/check", headers=headers)
                assert chk.status_code == 200

                events = []
                for _ in range(5):
                    msg = ws.receive_json()
                    events.append(msg)
                    if msg["event"] == "check_result" and msg["data"]["endpoint_id"] == ep_id:
                        break
                assert any(
                    m["event"] == "check_result" and m["data"]["status"] == "UP" for m in events
                )
    finally:
        server.shutdown()
        server.server_close()
