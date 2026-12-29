from datetime import datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.models import (
    AlertType,
    CircuitState,
    EndpointStatus,
    FailureCategory,
    IncidentSeverity,
    IncidentStatus,
    NotificationChannel,
    NotificationStatus,
)
from app.services.ssrf_service import SsrfError, validate_url_syntax

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


# ================================
# Auth & User Schemas
# ================================
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)
    full_name: str | None = Field(default=None, max_length=120)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=72)


class UserProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=72)
    new_password: str = Field(..., min_length=8, max_length=72)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    full_name: str | None = None
    role: str
    is_active: bool
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class UserPreferenceSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    default_poll_interval_seconds: int = Field(default=60, ge=5, le=3600)
    default_timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)
    email_notifications_enabled: bool = False
    webhook_notifications_enabled: bool = False
    alert_email: EmailStr | None = None
    webhook_url: str | None = None
    notify_on_down: bool = True
    notify_on_recovery: bool = True
    notify_on_high_latency: bool = True
    notify_on_repeated_failure: bool = True
    alert_cooldown_seconds: int = Field(default=300, ge=30, le=86400)
    timezone: str = Field(default="UTC", max_length=64)

    @field_validator("webhook_url")
    @classmethod
    def validate_webhook_url(cls, v: str | None) -> str | None:
        if v is None or v.strip() == "":
            return None
        try:
            return validate_url_syntax(v)
        except SsrfError as exc:
            raise ValueError(str(exc)) from exc


# ================================
# Monitoring Configuration Schemas
# ================================
class MonitoringConfigSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    failure_threshold: int = Field(default=2, ge=1, le=20)
    recovery_threshold: int = Field(default=1, ge=1, le=10)
    max_retries: int = Field(default=2, ge=0, le=5)
    retry_base_delay_ms: int = Field(default=250, ge=50, le=5000)
    retry_max_delay_ms: int = Field(default=3000, ge=100, le=30000)
    circuit_breaker_threshold: int = Field(default=5, ge=2, le=50)
    circuit_breaker_cooldown_seconds: int = Field(default=120, ge=10, le=3600)
    alert_cooldown_seconds: int = Field(default=300, ge=30, le=86400)
    verify_ssl: bool = True
    follow_redirects: bool = True
    max_redirects: int = Field(default=3, ge=0, le=10)


class MonitoringConfigUpdate(BaseModel):
    failure_threshold: int | None = Field(default=None, ge=1, le=20)
    recovery_threshold: int | None = Field(default=None, ge=1, le=10)
    max_retries: int | None = Field(default=None, ge=0, le=5)
    retry_base_delay_ms: int | None = Field(default=None, ge=50, le=5000)
    retry_max_delay_ms: int | None = Field(default=None, ge=100, le=30000)
    circuit_breaker_threshold: int | None = Field(default=None, ge=2, le=50)
    circuit_breaker_cooldown_seconds: int | None = Field(default=None, ge=10, le=3600)
    alert_cooldown_seconds: int | None = Field(default=None, ge=30, le=86400)
    verify_ssl: bool | None = None
    follow_redirects: bool | None = None
    max_redirects: int | None = Field(default=None, ge=0, le=10)


# ================================
# Endpoint Schemas
# ================================
class EndpointCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    url: str = Field(..., description="Target HTTP/HTTPS endpoint URL")
    http_method: str = Field("GET", pattern="^(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)$")
    request_headers: dict[str, str] | None = None
    request_body: str | None = Field(default=None, max_length=16384)
    expected_status_code: int = Field(200, ge=100, le=599)
    check_interval_seconds: int = Field(60, ge=5, le=3600)
    timeout_seconds: float = Field(10.0, ge=1.0, le=60.0)
    degraded_threshold_ms: float = Field(1000.0, ge=50.0, le=30000.0)
    config: MonitoringConfigSchema | None = None

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        raw = v.strip()
        if not (raw.lower().startswith("http://") or raw.lower().startswith("https://")):
            if "://" in raw:
                raise ValueError("Only http:// and https:// URLs are permitted.")
            raw = "https://" + raw
        try:
            return validate_url_syntax(raw)
        except SsrfError as exc:
            raise ValueError(str(exc)) from exc


class EndpointUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    url: str | None = None
    http_method: str | None = Field(default=None, pattern="^(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)$")
    request_headers: dict[str, str] | None = None
    request_body: str | None = Field(default=None, max_length=16384)
    expected_status_code: int | None = Field(default=None, ge=100, le=599)
    check_interval_seconds: int | None = Field(default=None, ge=5, le=3600)
    timeout_seconds: float | None = Field(default=None, ge=1.0, le=60.0)
    degraded_threshold_ms: float | None = Field(default=None, ge=50.0, le=30000.0)
    is_active: bool | None = None
    config: MonitoringConfigUpdate | None = None

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str | None) -> str | None:
        if v is None:
            return None
        raw = v.strip()
        if not (raw.lower().startswith("http://") or raw.lower().startswith("https://")):
            if "://" in raw:
                raise ValueError("Only http:// and https:// URLs are permitted.")
            raw = "https://" + raw
        try:
            return validate_url_syntax(raw)
        except SsrfError as exc:
            raise ValueError(str(exc)) from exc


class HealthCheckLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    endpoint_id: str
    timestamp: datetime
    status_code: int | None = None
    response_time_ms: float | None = None
    dns_time_ms: float | None = None
    connect_time_ms: float | None = None
    ttfb_ms: float | None = None
    is_success: bool
    failure_category: FailureCategory
    attempt_count: int
    resolved_ip: str | None = None
    error_message: str | None = None


class EndpointResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    name: str
    url: str
    http_method: str
    request_headers: dict[str, str] | None = None
    expected_status_code: int
    check_interval_seconds: int
    timeout_seconds: float
    degraded_threshold_ms: float
    is_active: bool
    current_status: EndpointStatus
    last_latency_ms: float | None = None
    last_dns_ms: float | None = None
    last_connect_ms: float | None = None
    last_ttfb_ms: float | None = None
    last_status_code: int | None = None
    last_error_message: str | None = None
    last_failure_category: FailureCategory
    last_checked_at: datetime | None = None
    next_check_at: datetime | None = None
    consecutive_failures: int
    consecutive_successes: int
    circuit_state: CircuitState
    uptime_percentage_24h: float
    created_at: datetime
    updated_at: datetime
    config: MonitoringConfigSchema | None = None
    recent_logs: list[HealthCheckLogItem] | None = None


# ================================
# Incident & Notification Schemas
# ================================
class IncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    endpoint_id: str
    user_id: str
    endpoint_name: str | None = None
    endpoint_url: str | None = None
    status: IncidentStatus
    severity: IncidentSeverity
    alert_type: AlertType
    title: str
    message: str
    failure_category: FailureCategory
    failure_count: int
    acknowledgement_note: str | None = None
    started_at: datetime
    acknowledged_at: datetime | None = None
    resolved_at: datetime | None = None
    duration_seconds: float | None = None


class IncidentAcknowledgeRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class IncidentResolveRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class NotificationLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    endpoint_id: str | None = None
    incident_id: str | None = None
    channel: NotificationChannel
    event_type: AlertType
    recipient: str
    subject: str
    message: str
    status: NotificationStatus
    error_detail: str | None = None
    created_at: datetime


class TestNotificationRequest(BaseModel):
    channel: NotificationChannel = NotificationChannel.EMAIL


# ================================
# Analytics & Worker Health Schemas
# ================================
class LatencyPoint(BaseModel):
    timestamp: str
    iso_timestamp: datetime
    latency_ms: float
    dns_time_ms: float | None = None
    connect_time_ms: float | None = None
    ttfb_ms: float | None = None
    status_code: int | None = None
    is_success: bool


class StatusDistributionItem(BaseModel):
    status_code: str
    count: int


class LatencyBucketItem(BaseModel):
    range_label: str
    count: int


class EndpointDetailResponse(BaseModel):
    endpoint: EndpointResponse
    latency_history: list[LatencyPoint]
    uptime_percentage: float
    total_checks: int
    successful_checks: int
    failed_checks: int
    avg_latency_ms: float
    min_latency_ms: float
    max_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    status_distribution: list[StatusDistributionItem]
    latency_distribution: list[LatencyBucketItem]
    recent_incidents: list[IncidentResponse]


class AvailabilityTrendPoint(BaseModel):
    bucket: str
    uptime_pct: float
    avg_latency_ms: float
    p95_latency_ms: float
    total_checks: int
    failed_checks: int


class EndpointComparisonItem(BaseModel):
    endpoint_id: str
    name: str
    current_status: EndpointStatus
    uptime_24h: float
    avg_latency_ms: float
    p95_latency_ms: float
    total_checks: int
    incident_count: int


class DashboardSummary(BaseModel):
    total_endpoints: int
    healthy_endpoints: int
    degraded_endpoints: int
    down_endpoints: int
    pending_endpoints: int
    global_uptime_24h: float
    average_latency_ms: float
    p95_latency_ms: float
    active_incidents_count: int
    open_incidents_count: int
    acknowledged_incidents_count: int
    total_checks_recorded: int


class AnalyticsOverviewResponse(BaseModel):
    summary: DashboardSummary
    trends: list[AvailabilityTrendPoint]
    endpoint_comparison: list[EndpointComparisonItem]
    status_distribution: list[StatusDistributionItem]


class WorkerHealthResponse(BaseModel):
    is_running: bool
    started_at: datetime | None = None
    last_heartbeat_at: datetime | None = None
    active_checks: int
    concurrency_limit: int
    total_checks_executed: int
    total_failures: int
    checks_per_minute: float
    avg_check_duration_ms: float
    active_websocket_connections: int
    cpu_percent: float
    memory_mb: float
    extra: dict[str, Any] = Field(default_factory=dict)
