import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.security import utc_now
from app.db.database import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


class EndpointStatus(str, enum.Enum):
    UP = "UP"
    DOWN = "DOWN"
    DEGRADED = "DEGRADED"
    PENDING = "PENDING"


class CircuitState(str, enum.Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class FailureCategory(str, enum.Enum):
    NONE = "NONE"
    DNS_FAILURE = "DNS_FAILURE"
    CONNECTION_ERROR = "CONNECTION_ERROR"
    TLS_ERROR = "TLS_ERROR"
    TIMEOUT = "TIMEOUT"
    HTTP_4XX = "HTTP_4XX"
    HTTP_5XX = "HTTP_5XX"
    UNEXPECTED_STATUS = "UNEXPECTED_STATUS"
    SSRF_BLOCKED = "SSRF_BLOCKED"
    REDIRECT_LIMIT = "REDIRECT_LIMIT"
    CIRCUIT_OPEN = "CIRCUIT_OPEN"
    UNKNOWN = "UNKNOWN"


class IncidentStatus(str, enum.Enum):
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"


class IncidentSeverity(str, enum.Enum):
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"


class AlertType(str, enum.Enum):
    DOWN = "DOWN"
    HIGH_LATENCY = "HIGH_LATENCY"
    RECOVERED = "RECOVERED"
    REPEATED_FAILURE = "REPEATED_FAILURE"


class NotificationChannel(str, enum.Enum):
    EMAIL = "EMAIL"
    WEBHOOK = "WEBHOOK"
    IN_APP = "IN_APP"


class NotificationStatus(str, enum.Enum):
    SENT = "SENT"
    FAILED = "FAILED"
    SKIPPED_COOLDOWN = "SKIPPED_COOLDOWN"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(32), default="member", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    preferences: Mapped[Optional["UserPreference"]] = relationship(
        "UserPreference",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    endpoints: Mapped[list["MonitorEndpoint"]] = relationship(
        "MonitorEndpoint",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    incidents: Mapped[list["Incident"]] = relationship(
        "Incident",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    notifications: Mapped[list["NotificationLog"]] = relationship(
        "NotificationLog",
        back_populates="user",
        cascade="all, delete-orphan",
    )


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    default_poll_interval_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    default_timeout_seconds: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    email_notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    webhook_notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    alert_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    webhook_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    notify_on_down: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_on_recovery: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_on_high_latency: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_on_repeated_failure: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    alert_cooldown_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    user: Mapped["User"] = relationship("User", back_populates="preferences")


class MonitorEndpoint(Base):
    __tablename__ = "monitor_endpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    http_method: Mapped[str] = mapped_column(String(10), default="GET", nullable=False)
    request_headers_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    request_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_status_code: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    check_interval_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    timeout_seconds: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    degraded_threshold_ms: Mapped[float] = mapped_column(Float, default=1000.0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    current_status: Mapped[EndpointStatus] = mapped_column(
        SQLEnum(EndpointStatus), default=EndpointStatus.PENDING, nullable=False
    )
    last_latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_dns_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_connect_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_ttfb_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_failure_category: Mapped[FailureCategory] = mapped_column(
        SQLEnum(FailureCategory), default=FailureCategory.NONE, nullable=False
    )
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    consecutive_successes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    circuit_state: Mapped[CircuitState] = mapped_column(
        SQLEnum(CircuitState), default=CircuitState.CLOSED, nullable=False
    )
    circuit_opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    circuit_next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    uptime_percentage_24h: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_monitor_endpoints_user_name"),
        Index("idx_endpoints_user_active", "user_id", "is_active"),
        Index("idx_endpoints_active_next_check", "is_active", "next_check_at"),
    )

    user: Mapped["User"] = relationship("User", back_populates="endpoints")
    config: Mapped[Optional["MonitoringConfig"]] = relationship(
        "MonitoringConfig",
        back_populates="endpoint",
        uselist=False,
        cascade="all, delete-orphan",
    )
    logs: Mapped[list["HealthCheckLog"]] = relationship(
        "HealthCheckLog",
        back_populates="endpoint",
        cascade="all, delete-orphan",
        order_by="desc(HealthCheckLog.timestamp)",
    )
    incidents: Mapped[list["Incident"]] = relationship(
        "Incident",
        back_populates="endpoint",
        cascade="all, delete-orphan",
        order_by="desc(Incident.started_at)",
    )


class MonitoringConfig(Base):
    __tablename__ = "monitoring_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    endpoint_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("monitor_endpoints.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    failure_threshold: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    recovery_threshold: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    retry_base_delay_ms: Mapped[int] = mapped_column(Integer, default=250, nullable=False)
    retry_max_delay_ms: Mapped[int] = mapped_column(Integer, default=3000, nullable=False)
    circuit_breaker_threshold: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    circuit_breaker_cooldown_seconds: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    alert_cooldown_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    verify_ssl: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    follow_redirects: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_redirects: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    endpoint: Mapped["MonitorEndpoint"] = relationship("MonitorEndpoint", back_populates="config")


class HealthCheckLog(Base):
    __tablename__ = "health_check_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    endpoint_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("monitor_endpoints.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    dns_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    connect_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    ttfb_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    failure_category: Mapped[FailureCategory] = mapped_column(
        SQLEnum(FailureCategory), default=FailureCategory.NONE, nullable=False
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    resolved_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("idx_health_logs_endpoint_time", "endpoint_id", "timestamp"),
        Index("idx_health_logs_endpoint_success_time", "endpoint_id", "is_success", "timestamp"),
    )

    endpoint: Mapped["MonitorEndpoint"] = relationship("MonitorEndpoint", back_populates="logs")


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    endpoint_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("monitor_endpoints.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[IncidentStatus] = mapped_column(
        SQLEnum(IncidentStatus), default=IncidentStatus.OPEN, nullable=False, index=True
    )
    severity: Mapped[IncidentSeverity] = mapped_column(
        SQLEnum(IncidentSeverity), default=IncidentSeverity.CRITICAL, nullable=False
    )
    alert_type: Mapped[AlertType] = mapped_column(
        SQLEnum(AlertType), default=AlertType.DOWN, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    failure_category: Mapped[FailureCategory] = mapped_column(
        SQLEnum(FailureCategory), default=FailureCategory.UNKNOWN, nullable=False
    )
    failure_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    acknowledgement_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("idx_incidents_endpoint_status", "endpoint_id", "status"),
        Index("idx_incidents_user_started", "user_id", "started_at"),
    )

    endpoint: Mapped["MonitorEndpoint"] = relationship("MonitorEndpoint", back_populates="incidents")
    user: Mapped["User"] = relationship("User", back_populates="incidents")


class NotificationLog(Base):
    __tablename__ = "notification_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    endpoint_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("monitor_endpoints.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    incident_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("incidents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    channel: Mapped[NotificationChannel] = mapped_column(SQLEnum(NotificationChannel), nullable=False)
    event_type: Mapped[AlertType] = mapped_column(SQLEnum(AlertType), nullable=False)
    recipient: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[NotificationStatus] = mapped_column(SQLEnum(NotificationStatus), nullable=False)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )

    __table_args__ = (Index("idx_notifications_user_created", "user_id", "created_at"),)

    user: Mapped["User"] = relationship("User", back_populates="notifications")
