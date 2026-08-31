import pytest
from app.services.poller import poller
from app.models.models import MonitorEndpoint, EndpointStatus, IncidentAlert, AlertType
from app.db import database
from sqlalchemy.future import select

@pytest.mark.asyncio
async def test_check_endpoint_health(test_endpoint):
    # Check endpoint against live URL
    result = await poller.check_endpoint(test_endpoint.id)
    assert "error" not in result or "Connection failed" in result.get("error_message", "")
    assert "uptime_24h" in result

@pytest.mark.asyncio
async def test_incident_alert_lifecycle():
    async with database.AsyncSessionLocal() as db:
        # Create a non-existent URL endpoint to force a DOWN transition
        bad_endpoint = MonitorEndpoint(
            name="Failing Microservice",
            url="https://non-existent-domain-xyz9876543210.com/health",
            http_method="GET",
            expected_status_code=200,
            check_interval_seconds=60,
            timeout_seconds=2.0,
            is_active=True,
            current_status=EndpointStatus.UP, # Start UP to trigger alert on transition to DOWN
            uptime_percentage_24h=100.0
        )
        db.add(bad_endpoint)
        await db.commit()
        await db.refresh(bad_endpoint)
        bad_id = bad_endpoint.id

    # Check failing endpoint
    res = await poller.check_endpoint(bad_id)
    assert res["status"] == "DOWN"

    # Verify IncidentAlert was created
    async with database.AsyncSessionLocal() as db:
        stmt = select(IncidentAlert).where(IncidentAlert.endpoint_id == bad_id)
        alert_res = await db.execute(stmt)
        alerts = alert_res.scalars().all()
        assert len(alerts) >= 1
        assert alerts[0].alert_type == AlertType.DOWN
        assert alerts[0].resolved is False
