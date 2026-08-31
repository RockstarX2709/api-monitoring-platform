from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional, List
from datetime import datetime
from app.models.models import EndpointStatus, AlertType

# ================================
# Auth Schemas
# ================================
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)
    full_name: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: Optional[str] = None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

# ================================
# Endpoint Schemas
# ================================
class EndpointCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    url: str = Field(..., description="Target endpoint URL")
    http_method: Optional[str] = Field("GET", pattern="^(GET|POST|PUT|DELETE|PATCH|HEAD)$")
    expected_status_code: Optional[int] = Field(200, ge=100, le=599)
    check_interval_seconds: Optional[int] = Field(60, ge=10, le=3600)
    timeout_seconds: Optional[float] = Field(10.0, ge=1.0, le=60.0)

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        v = v.strip()
        if not (v.startswith("http://") or v.startswith("https://")):
            v = "https://" + v
        return v

class EndpointUpdate(BaseModel):
    name: Optional[str] = None
    url: Optional[str] = None
    http_method: Optional[str] = None
    expected_status_code: Optional[int] = None
    check_interval_seconds: Optional[int] = None
    timeout_seconds: Optional[float] = None
    is_active: Optional[bool] = None

class HealthCheckLogItem(BaseModel):
    id: str
    timestamp: datetime
    status_code: Optional[int] = None
    response_time_ms: Optional[float] = None
    is_success: bool
    error_message: Optional[str] = None

    class Config:
        from_attributes = True

class EndpointResponse(BaseModel):
    id: str
    user_id: Optional[str] = None
    name: str
    url: str
    http_method: str
    expected_status_code: int
    check_interval_seconds: int
    timeout_seconds: float
    is_active: bool
    current_status: EndpointStatus
    last_latency_ms: Optional[float] = None
    last_status_code: Optional[int] = None
    last_error_message: Optional[str] = None
    last_checked_at: Optional[datetime] = None
    uptime_percentage_24h: float
    created_at: datetime
    recent_logs: Optional[List[HealthCheckLogItem]] = None

    class Config:
        from_attributes = True

# ================================
# Timeseries & Analytics Schemas
# ================================
class LatencyPoint(BaseModel):
    timestamp: str
    latency_ms: float
    status_code: Optional[int] = None
    is_success: bool

class EndpointDetailResponse(BaseModel):
    endpoint: EndpointResponse
    latency_history_24h: List[LatencyPoint]
    uptime_percentage: float
    total_checks_24h: int
    avg_latency_24h_ms: float
    min_latency_24h_ms: float
    max_latency_24h_ms: float

class DashboardSummary(BaseModel):
    total_endpoints: int
    healthy_endpoints: int
    degraded_endpoints: int
    down_endpoints: int
    global_uptime_24h: float
    average_latency_ms: float
    active_incidents_count: int
    total_checks_recorded: int

# ================================
# Alert Schemas
# ================================
class IncidentAlertResponse(BaseModel):
    id: str
    endpoint_id: str
    endpoint_name: Optional[str] = None
    endpoint_url: Optional[str] = None
    alert_type: AlertType
    message: str
    resolved: bool
    started_at: datetime
    resolved_at: Optional[datetime] = None

    class Config:
        from_attributes = True
