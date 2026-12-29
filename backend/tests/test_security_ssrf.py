import pytest
from app.core.config import settings
from app.core.logging import redact_secrets
from app.models.models import FailureCategory, MonitorEndpoint, MonitoringConfig, EndpointStatus
from app.services.poller import poller
from app.services.ssrf_service import (
    SsrfConnectError,
    SsrfError,
    SsrfSafeNetworkBackend,
    is_ip_public,
    resolve_and_validate_host,
    validate_url_syntax,
)
from tests.conftest import TestAsyncSessionLocal


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "ftp://example.com/file",
        "http://user:pass@example.com",
        "http://localhost:8000/health",
        "http://localhost.localdomain/admin",
        "http://127.0.0.1/metrics",
        "http://10.0.0.5/internal",
        "http://172.16.0.10/status",
        "http://192.168.1.1/router",
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://[::1]:8000/",
        "http://[::ffff:127.0.0.1]/",
        "http://[fe80::1]/",
        "http://[fc00::1]/",
        "http://2130706433/",
        "http://0x7f000001/",
        "https://api.example.com\r\nInjected: header",
    ],
)
def test_ssrf_blocks_malicious_urls(monkeypatch, bad_url):
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_MONITORING_URLS", False)
    with pytest.raises(SsrfError):
        validate_url_syntax(bad_url)


@pytest.mark.parametrize(
    "ip,expected",
    [
        ("8.8.8.8", True),
        ("1.1.1.1", True),
        ("93.184.216.34", True),
        ("127.0.0.1", False),
        ("10.10.1.1", False),
        ("172.17.0.2", False),
        ("192.168.0.100", False),
        ("169.254.169.254", False),
        ("100.64.0.1", False),
        ("::1", False),
        ("::ffff:10.0.0.1", False),
        ("fe80::1", False),
        ("fc00::1", False),
    ],
)
def test_ip_public_classification(ip, expected):
    assert is_ip_public(ip) is expected


@pytest.mark.asyncio
async def test_dns_rebinding_blocked_in_network_backend(monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_MONITORING_URLS", False)

    async def fake_resolve(hostname, port, allow_private=None):
        return ["127.0.0.1"], 1.2

    monkeypatch.setattr("app.services.ssrf_service.resolve_and_validate_host", fake_resolve)
    backend = SsrfSafeNetworkBackend(allow_private=False)

    # First verify resolve_and_validate_host directly with mocked loop.getaddrinfo
    monkeypatch.undo()
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_MONITORING_URLS", False)

    class FakeLoop:
        async def getaddrinfo(self, host, port, type=None):
            return [(2, 1, 6, "", ("169.254.169.254", port))]

    monkeypatch.setattr("asyncio.get_running_loop", lambda: FakeLoop())
    with pytest.raises(SsrfError):
        await resolve_and_validate_host("evil-rebind.example", 80, allow_private=False)

    with pytest.raises(SsrfConnectError):
        await backend.connect_tcp("evil-rebind.example", 80)


@pytest.mark.asyncio
async def test_redirect_to_metadata_is_blocked_at_runtime(
    monkeypatch, test_user, local_target_server
):
    # Allow local test server on 127.0.0.1; cloud metadata 169.254.169.254 is always blocked
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_MONITORING_URLS", True)

    async with TestAsyncSessionLocal() as db:
        ep = MonitorEndpoint(
            user_id=test_user.id,
            name="Redirect SSRF Test",
            url=f"{local_target_server.base_url}/redirect-ssrf",
            http_method="GET",
            expected_status_code=200,
            check_interval_seconds=60,
            timeout_seconds=5.0,
            is_active=True,
            current_status=EndpointStatus.PENDING,
        )
        db.add(ep)
        await db.flush()
        db.add(MonitoringConfig(endpoint_id=ep.id, follow_redirects=True, max_retries=0))
        await db.commit()
        ep_id = ep.id

    result = await poller.check_endpoint(ep_id, manual=True)
    assert result["is_success"] is False
    assert result["failure_category"] == FailureCategory.SSRF_BLOCKED.value


@pytest.mark.asyncio
async def test_api_rejects_ssrf_endpoint_registration(monkeypatch, client, user_token):
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_MONITORING_URLS", False)
    resp = await client.post(
        "/api/v1/endpoints",
        json={"name": "Metadata Probe", "url": "http://169.254.169.254/latest/meta-data/"},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 422


def test_secret_redaction():
    raw = "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.abc.def smtp_password=mysecret123"
    masked = redact_secrets(raw)
    assert "eyJhbGciOiJIUzI1NiJ9" not in masked
    assert "mysecret123" not in masked
    assert "[REDACTED]" in masked
