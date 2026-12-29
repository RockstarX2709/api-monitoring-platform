import pytest
from app.core.config import settings


@pytest.mark.asyncio
async def test_health_endpoints(client):
    res = await client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"

    ready = await client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "connected"


@pytest.mark.asyncio
async def test_auth_lifecycle_and_profile(client):
    # Register
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "operator@infra.io",
            "password": "StrongPassword123",
            "full_name": "Infra Operator",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Duplicate email conflict
    dup = await client.post(
        "/api/v1/auth/register",
        json={"email": "operator@infra.io", "password": "StrongPassword123"},
    )
    assert dup.status_code == 409

    # Wrong password
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "operator@infra.io", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # Valid login
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "operator@infra.io", "password": "StrongPassword123"},
    )
    assert login.status_code == 200

    # Update profile & change password
    patch_me = await client.patch(
        "/api/v1/auth/me",
        json={"full_name": "Principal SRE"},
        headers=headers,
    )
    assert patch_me.status_code == 200
    assert patch_me.json()["full_name"] == "Principal SRE"

    chg = await client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "StrongPassword123", "new_password": "NewStrongPassword456"},
        headers=headers,
    )
    assert chg.status_code == 200

    relogin = await client.post(
        "/api/v1/auth/login",
        json={"email": "operator@infra.io", "password": "NewStrongPassword456"},
    )
    assert relogin.status_code == 200

    # Demo login
    demo = await client.post("/api/v1/auth/demo")
    assert demo.status_code == 200
    assert "demo.engineer" in demo.json()["user"]["email"]


@pytest.mark.asyncio
async def test_endpoint_crud_and_tenant_isolation(
    monkeypatch, client, user_token, second_user_token, local_target_server
):
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_MONITORING_URLS", True)
    headers_a = {"Authorization": f"Bearer {user_token}"}
    headers_b = {"Authorization": f"Bearer {second_user_token}"}

    # Unauthenticated blocked
    assert (await client.get("/api/v1/endpoints")).status_code == 401

    # Create endpoint as User A
    create_resp = await client.post(
        "/api/v1/endpoints",
        json={
            "name": "Local Payment API",
            "url": f"{local_target_server.base_url}/ok",
            "http_method": "GET",
            "expected_status_code": 200,
            "check_interval_seconds": 30,
            "timeout_seconds": 5.0,
            "degraded_threshold_ms": 500.0,
            "request_headers": {"X-Probe": "api-pulse"},
        },
        headers=headers_a,
    )
    assert create_resp.status_code == 201
    ep_id = create_resp.json()["id"]

    # User A sees it; User B does NOT
    list_a = await client.get("/api/v1/endpoints", headers=headers_a)
    assert list_a.status_code == 200
    assert list_a.json()["total"] == 1

    list_b = await client.get("/api/v1/endpoints", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0

    # User B cannot access, update, check, or delete User A's endpoint
    assert (await client.get(f"/api/v1/endpoints/{ep_id}", headers=headers_b)).status_code == 404
    assert (
        await client.put(f"/api/v1/endpoints/{ep_id}", json={"name": "Hijacked"}, headers=headers_b)
    ).status_code == 404
    assert (await client.post(f"/api/v1/endpoints/{ep_id}/check", headers=headers_b)).status_code == 404
    assert (await client.delete(f"/api/v1/endpoints/{ep_id}", headers=headers_b)).status_code == 404

    # User A updates endpoint, triggers manual check and retrieves detail + paginated logs
    upd = await client.put(
        f"/api/v1/endpoints/{ep_id}",
        json={"name": "Local Payment API v2", "check_interval_seconds": 45},
        headers=headers_a,
    )
    assert upd.status_code == 200
    assert upd.json()["name"] == "Local Payment API v2"

    chk = await client.post(f"/api/v1/endpoints/{ep_id}/check", headers=headers_a)
    assert chk.status_code == 200
    assert chk.json()["current_status"] == "UP"

    summary = await client.get("/api/v1/analytics/summary", headers=headers_a)
    assert summary.status_code == 200
    assert summary.json()["total_endpoints"] == 1

    detail = await client.get(f"/api/v1/endpoints/{ep_id}?hours=24", headers=headers_a)
    assert detail.status_code == 200
    body = detail.json()
    assert body["total_checks"] >= 1
    assert "p95_latency_ms" in body

    logs = await client.get(f"/api/v1/endpoints/{ep_id}/logs?page=1&page_size=10", headers=headers_a)
    assert logs.status_code == 200
    assert logs.json()["total"] >= 1

    # Analytics summary & overview & worker health
    ov = await client.get("/api/v1/analytics/overview?hours=24", headers=headers_a)
    assert ov.status_code == 200
    assert ov.json()["summary"]["total_endpoints"] == 1

    wh = await client.get("/api/v1/analytics/worker-health", headers=headers_a)
    assert wh.status_code == 200
    assert "concurrency_limit" in wh.json()

    # Delete endpoint
    assert (await client.delete(f"/api/v1/endpoints/{ep_id}", headers=headers_a)).status_code == 204


@pytest.mark.asyncio
async def test_notification_preferences_and_rate_limit(client, user_token, monkeypatch):
    headers = {"Authorization": f"Bearer {user_token}"}

    pref = await client.get("/api/v1/notifications/preferences", headers=headers)
    assert pref.status_code == 200

    upd = await client.put(
        "/api/v1/notifications/preferences",
        json={
            "default_poll_interval_seconds": 30,
            "default_timeout_seconds": 8.0,
            "email_notifications_enabled": True,
            "webhook_notifications_enabled": False,
            "alert_email": "oncall@testcorp.com",
            "webhook_url": None,
            "notify_on_down": True,
            "notify_on_recovery": True,
            "notify_on_high_latency": True,
            "notify_on_repeated_failure": True,
            "alert_cooldown_seconds": 120,
            "timezone": "UTC",
        },
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.json()["alert_cooldown_seconds"] == 120

    test_notif = await client.post(
        "/api/v1/notifications/test",
        json={"channel": "IN_APP"},
        headers=headers,
    )
    assert test_notif.status_code == 200
    assert test_notif.json()["status"] == "SENT"

    logs = await client.get("/api/v1/notifications/logs", headers=headers)
    assert logs.status_code == 200
    assert logs.json()["total"] >= 1

    # Verify auth rate limit returns 429 when exceeded
    monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_MINUTE", 2)
    for _ in range(2):
        await client.post("/api/v1/auth/login", json={"email": "x@y.com", "password": "wrong"})
    limited = await client.post("/api/v1/auth/login", json={"email": "x@y.com", "password": "wrong"})
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers
