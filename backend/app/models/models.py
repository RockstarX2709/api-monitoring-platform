import uuid
import enum
from datetime import datetime
from sqlalchemy import (
    Column, String, Text, DateTime, ForeignKey, Integer, Float, Boolean, Enum as SQLEnum, Index
)
from sqlalchemy.orm import relationship
from app.db.database import Base

def generate_uuid() -> str:
    return str(uuid.uuid4())

class EndpointStatus(str, enum.Enum):
    UP = "UP"
    DOWN = "DOWN"
    DEGRADED = "DEGRADED"
    PENDING = "PENDING"

class AlertType(str, enum.Enum):
    DOWN = "DOWN"
    DEGRADED = "DEGRADED"
    RECOVERED = "RECOVERED"

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name: str = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    endpoints = relationship("MonitorEndpoint", back_populates="user", cascade="all, delete-orphan")

class MonitorEndpoint(Base):
    __tablename__ = "monitor_endpoints"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    name = Column(String(100), nullable=False)
    url = Column(Text, nullable=False)
    http_method = Column(String(10), default="GET", nullable=False)
    expected_status_code = Column(Integer, default=200, nullable=False)
    check_interval_seconds = Column(Integer, default=60, nullable=False)
    timeout_seconds = Column(Float, default=10.0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    
    # Real-time state
    current_status = Column(SQLEnum(EndpointStatus), default=EndpointStatus.PENDING, nullable=False)
    last_latency_ms = Column(Float, nullable=True)
    last_status_code = Column(Integer, nullable=True)
    last_error_message = Column(Text, nullable=True)
    last_checked_at = Column(DateTime, nullable=True)
    uptime_percentage_24h = Column(Float, default=100.0, nullable=False)
    
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="endpoints")
    logs = relationship("HealthCheckLog", back_populates="endpoint", cascade="all, delete-orphan", order_by="desc(HealthCheckLog.timestamp)")
    alerts = relationship("IncidentAlert", back_populates="endpoint", cascade="all, delete-orphan", order_by="desc(IncidentAlert.started_at)")

class HealthCheckLog(Base):
    __tablename__ = "health_check_logs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    endpoint_id = Column(String(36), ForeignKey("monitor_endpoints.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    status_code = Column(Integer, nullable=True)
    response_time_ms = Column(Float, nullable=True)
    is_success = Column(Boolean, nullable=False)
    error_message = Column(Text, nullable=True)

    endpoint = relationship("MonitorEndpoint", back_populates="logs")

class IncidentAlert(Base):
    __tablename__ = "incident_alerts"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    endpoint_id = Column(String(36), ForeignKey("monitor_endpoints.id", ondelete="CASCADE"), nullable=False, index=True)
    alert_type = Column(SQLEnum(AlertType), nullable=False)
    message = Column(Text, nullable=False)
    resolved = Column(Boolean, default=False, nullable=False, index=True)
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    resolved_at = Column(DateTime, nullable=True)

    endpoint = relationship("MonitorEndpoint", back_populates="alerts")

Index("idx_health_logs_endpoint_time", HealthCheckLog.endpoint_id, HealthCheckLog.timestamp.desc())
Index("idx_incident_alerts_endpoint_resolved", IncidentAlert.endpoint_id, IncidentAlert.resolved)
