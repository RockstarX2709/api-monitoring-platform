import pytest
from app.models.models import EndpointStatus

@pytest.mark.asyncio
async def test_auth_flows(client):
    # 1. Register
    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "operator@infra.io", "password": "securepass123", "full_name": "Infra Operator"}
    )
    assert reg_resp.status_code == 201
    data = reg_resp.json()
    assert "access_token" in data
    assert data["user"]["email"] == "operator@infra.io"

    # 2. Login
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "operator@infra.io", "password": "securepass123"}
    )
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()

    # 3. 1-Click Demo Login
    demo_resp = await client.post("/api/v1/auth/demo")
    assert demo_resp.status_code == 200
    assert "demo.engineer" in demo_resp.json()["user"]["email"]

@pytest.mark.asyncio
async def test_endpoint_crud(client, user_token):
    # 1. Create Endpoint
    create_resp = await client.post(
        "/api/v1/endpoints",
        json={
            "name": "Payment Gateway API",
            "url": "https://httpbin.org/status/200",
            "http_method": "GET",
            "expected_status_code": 200,
            "check_interval_seconds": 60,
            "timeout_seconds": 5.0
        },
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert create_resp.status_code == 201
    endpoint = create_resp.json()
    endpoint_id = endpoint["id"]
    assert endpoint["name"] == "Payment Gateway API"
    assert endpoint["uptime_percentage_24h"] == 100.0

    # 2. List Endpoints
    list_resp = await client.get(
        "/api/v1/endpoints",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert list_resp.status_code == 200
    assert len(list_resp.json()) >= 1

    # 3. Trigger Manual Check
    check_resp = await client.post(
        f"/api/v1/endpoints/{endpoint_id}/check",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert check_resp.status_code == 200

    # 4. Get Endpoint Detail with Timeseries
    detail_resp = await client.get(
        f"/api/v1/endpoints/{endpoint_id}?hours=24",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert "latency_history_24h" in detail
    assert "uptime_percentage" in detail

    # 5. Delete Endpoint
    del_resp = await client.delete(
        f"/api/v1/endpoints/{endpoint_id}",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert del_resp.status_code == 204

@pytest.mark.asyncio
async def test_analytics_and_alerts(client, test_endpoint):
    # 1. Dashboard Summary
    summary_resp = await client.get("/api/v1/analytics/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert "total_endpoints" in summary
    assert "global_uptime_24h" in summary
    assert "average_latency_ms" in summary

    # 2. Alerts List
    alerts_resp = await client.get("/api/v1/alerts")
    assert alerts_resp.status_code == 200
    assert isinstance(alerts_resp.json(), list)
