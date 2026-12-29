import asyncio
from sqlalchemy import select
import pytest

from app.core.config import settings
from app.models.models import (
    CircuitState,
    EndpointStatus,
    FailureCategory,
    Incident,
    IncidentStatus,
    MonitorEndpoint,
    MonitoringConfig,
    NotificationLog,
)
from app.services.poller import poller
from tests.conftest import TestAsyncSessionLocal


@pytest.mark.asyncio
async def test_concurrent_polling_and_timing_metrics(
    monkeypatch, test_user, local_target_server
):
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_MONITORING_URLS", True)
    endpoint_ids = []

    async with TestAsyncSessionLocal() as db:
        for i in range(6):
            ep = MonitorEndpoint(
                user_id=test_user.id,
                name=f"Concurrent Target {i}",
                url=f"{local_target_server.base_url}/ok",
                http_method="GET",
                expected_status_code=200,
                check_interval_seconds=60,
                timeout_seconds=5.0,
                is_active=True,
                current_status=EndpointStatus.PENDING,
            )
            db.add(ep)
            await db.flush()
            db.add(MonitoringConfig(endpoint_id=ep.id))
            endpoint_ids.append(ep.id)
        await db.commit()

    count = await poller.poll_all_active_endpoints()
    assert count == 6

    async with TestAsyncSessionLocal() as db:
        eps = (await db.execute(select(MonitorEndpoint))).scalars().all()
        assert len(eps) == 6
        for ep in eps:
            assert ep.current_status == EndpointStatus.UP
            assert ep.last_latency_ms is not None and ep.last_latency_ms > 0
            assert ep.last_ttfb_ms is not None and ep.last_ttfb_ms > 0


@pytest.mark.asyncio
async def test_retry_transient_vs_permanent_4xx(
    monkeypatch, test_user, local_target_server
):
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_MONITORING_URLS", True)

    async with TestAsyncSessionLocal() as db:
        flaky_ep = MonitorEndpoint(
            user_id=test_user.id,
            name="Flaky Transient API",
            url=f"{local_target_server.base_url}/flaky",
            http_method="GET",
            expected_status_code=200,
            check_interval_seconds=60,
            timeout_seconds=3.0,
            is_active=True,
        )
        client_err_ep = MonitorEndpoint(
            user_id=test_user.id,
            name="Permanent 404 API",
            url=f"{local_target_server.base_url}/bad-client",
            http_method="GET",
            expected_status_code=200,
            check_interval_seconds=60,
            timeout_seconds=3.0,
            is_active=True,
        )
        db.add_all([flaky_ep, client_err_ep])
        await db.flush()
        db.add(
            MonitoringConfig(
                endpoint_id=flaky_ep.id,
                max_retries=3,
                retry_base_delay_ms=50,
                retry_max_delay_ms=100,
            )
        )
        db.add(
            MonitoringConfig(
                endpoint_id=client_err_ep.id,
                max_retries=3,
                retry_base_delay_ms=50,
            )
        )
        await db.commit()
        flaky_id, bad_id = flaky_ep.id, client_err_ep.id

    # /flaky fails 2 times with 503 then succeeds on attempt 3
    flaky_res = await poller.check_endpoint(flaky_id, manual=True)
    assert flaky_res["is_success"] is True
    assert flaky_res["attempt_count"] == 3
    assert flaky_res["status"] == "UP"

    # /bad-client returns 404 -> permanent error, must NOT retry
    bad_res = await poller.check_endpoint(bad_id, manual=True)
    assert bad_res["is_success"] is False
    assert bad_res["attempt_count"] == 1
    assert bad_res["failure_category"] == FailureCategory.HTTP_4XX.value


@pytest.mark.asyncio
async def test_timeout_and_redirect_limit(monkeypatch, test_user, local_target_server):
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_MONITORING_URLS", True)

    async with TestAsyncSessionLocal() as db:
        slow_ep = MonitorEndpoint(
            user_id=test_user.id,
            name="Slow Timeout API",
            url=f"{local_target_server.base_url}/slow",
            http_method="GET",
            expected_status_code=200,
            check_interval_seconds=60,
            timeout_seconds=0.05,
            is_active=True,
        )
        loop_ep = MonitorEndpoint(
            user_id=test_user.id,
            name="Redirect Loop API",
            url=f"{local_target_server.base_url}/redirect-loop",
            http_method="GET",
            expected_status_code=200,
            check_interval_seconds=60,
            timeout_seconds=3.0,
            is_active=True,
        )
        db.add_all([slow_ep, loop_ep])
        await db.flush()
        db.add(MonitoringConfig(endpoint_id=slow_ep.id, max_retries=0))
        db.add(MonitoringConfig(endpoint_id=loop_ep.id, max_retries=0, max_redirects=2))
        await db.commit()
        slow_id, loop_id = slow_ep.id, loop_ep.id

    slow_res = await poller.check_endpoint(slow_id, manual=True)
    assert slow_res["is_success"] is False
    assert slow_res["failure_category"] == FailureCategory.TIMEOUT.value

    loop_res = await poller.check_endpoint(loop_id, manual=True)
    assert loop_res["is_success"] is False
    assert loop_res["failure_category"] == FailureCategory.REDIRECT_LIMIT.value


@pytest.mark.asyncio
async def test_incident_deduplication_circuit_breaker_and_recovery(
    monkeypatch, client, user_token, test_user, local_target_server
):
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_MONITORING_URLS", True)
    headers = {"Authorization": f"Bearer {user_token}"}

    async with TestAsyncSessionLocal() as db:
        ep = MonitorEndpoint(
            user_id=test_user.id,
            name="Toggle Service",
            url=f"{local_target_server.base_url}/toggle",
            http_method="GET",
            expected_status_code=200,
            check_interval_seconds=60,
            timeout_seconds=3.0,
            is_active=True,
            current_status=EndpointStatus.UP,
        )
        db.add(ep)
        await db.flush()
        db.add(
            MonitoringConfig(
                endpoint_id=ep.id,
                failure_threshold=2,
                recovery_threshold=1,
                max_retries=0,
                circuit_breaker_threshold=3,
                circuit_breaker_cooldown_seconds=60,
                alert_cooldown_seconds=300,
            )
        )
        await db.commit()
        ep_id = ep.id

    # Force endpoint down
    local_target_server.mode = "down"

    # Failure 1: below failure_threshold=2 -> no incident yet
    res1 = await poller.check_endpoint(ep_id, manual=True)
    assert res1["status"] == "DOWN"
    async with TestAsyncSessionLocal() as db:
        incs = (await db.execute(select(Incident).where(Incident.endpoint_id == ep_id))).scalars().all()
        assert len(incs) == 0

    # Failure 2: reaches failure_threshold=2 -> opens 1 incident
    await poller.check_endpoint(ep_id, manual=True)
    async with TestAsyncSessionLocal() as db:
        incs = (await db.execute(select(Incident).where(Incident.endpoint_id == ep_id))).scalars().all()
        assert len(incs) == 1
        assert incs[0].status == IncidentStatus.OPEN
        assert incs[0].failure_count == 2
        inc_id = incs[0].id

    # Acknowledge incident via API
    ack = await client.post(
        f"/api/v1/incidents/{inc_id}/acknowledge",
        json={"note": "Investigating upstream 503"},
        headers=headers,
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "ACKNOWLEDGED"

    # Failure 3: deduplicated (still 1 incident, failure_count=3) & trips Circuit Breaker OPEN
    res3 = await poller.check_endpoint(ep_id, manual=True)
    assert res3["circuit_state"] == CircuitState.OPEN.value

    async with TestAsyncSessionLocal() as db:
        incs = (await db.execute(select(Incident).where(Incident.endpoint_id == ep_id))).scalars().all()
        assert len(incs) == 1
        assert incs[0].failure_count == 3

    # Scheduled check while Circuit Breaker is OPEN should skip remote request
    reqs_before = local_target_server.requests_received.get("/toggle", 0)
    skip_res = await poller.check_endpoint(ep_id, manual=False)
    assert skip_res.get("skipped") == "circuit_open"
    assert local_target_server.requests_received.get("/toggle", 0) == reqs_before

    # Restore service and trigger manual recovery probe
    local_target_server.mode = "healthy"
    rec_res = await poller.check_endpoint(ep_id, manual=True)
    assert rec_res["status"] == "UP"
    assert rec_res["circuit_state"] == CircuitState.CLOSED.value

    async with TestAsyncSessionLocal() as db:
        inc = (await db.execute(select(Incident).where(Incident.id == inc_id))).scalar_one()
        assert inc.status == IncidentStatus.RESOLVED
        assert inc.duration_seconds is not None and inc.duration_seconds >= 0
        notif_logs = (await db.execute(select(NotificationLog))).scalars().all()
        assert len(notif_logs) >= 2  # DOWN + RECOVERED

    # List incidents via API and test manual resolve on a fresh incident
    inc_list = await client.get("/api/v1/incidents?status=RESOLVED", headers=headers)
    assert inc_list.status_code == 200
    assert inc_list.json()["total"] == 1

    # Trigger another outage and test manual resolve endpoint + retention pruning
    local_target_server.mode = "down"
    await poller.check_endpoint(ep_id, manual=True)
    await poller.check_endpoint(ep_id, manual=True)
    open_list = await client.get("/api/v1/incidents?status=OPEN", headers=headers)
    assert open_list.status_code == 200
    assert open_list.json()["total"] == 1
    new_inc_id = open_list.json()["items"][0]["id"]

    resolved_resp = await client.post(
        f"/api/v1/incidents/{new_inc_id}/resolve",
        json={"note": "Manually mitigated"},
        headers=headers,
    )
    assert resolved_resp.status_code == 200
    assert resolved_resp.json()["status"] == "RESOLVED"

    pruned = await poller.prune_old_logs()
    assert pruned == 0
