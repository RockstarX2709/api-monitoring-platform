export type EndpointStatus = 'UP' | 'DOWN' | 'DEGRADED' | 'PENDING';
export type CircuitState = 'CLOSED' | 'OPEN' | 'HALF_OPEN';
export type FailureCategory =
  | 'NONE'
  | 'DNS_FAILURE'
  | 'CONNECTION_ERROR'
  | 'TLS_ERROR'
  | 'TIMEOUT'
  | 'HTTP_4XX'
  | 'HTTP_5XX'
  | 'UNEXPECTED_STATUS'
  | 'SSRF_BLOCKED'
  | 'REDIRECT_LIMIT'
  | 'CIRCUIT_OPEN'
  | 'UNKNOWN';
export type IncidentStatus = 'OPEN' | 'ACKNOWLEDGED' | 'RESOLVED';
export type IncidentSeverity = 'CRITICAL' | 'WARNING';
export type AlertType = 'DOWN' | 'HIGH_LATENCY' | 'RECOVERED' | 'REPEATED_FAILURE';
export type NotificationChannel = 'EMAIL' | 'WEBHOOK' | 'IN_APP';
export type NotificationStatus = 'SENT' | 'FAILED' | 'SKIPPED_COOLDOWN';

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface User {
  id: string;
  email: string;
  full_name?: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface UserPreference {
  default_poll_interval_seconds: number;
  default_timeout_seconds: number;
  email_notifications_enabled: boolean;
  webhook_notifications_enabled: boolean;
  alert_email?: string | null;
  webhook_url?: string | null;
  notify_on_down: boolean;
  notify_on_recovery: boolean;
  notify_on_high_latency: boolean;
  notify_on_repeated_failure: boolean;
  alert_cooldown_seconds: number;
  timezone: string;
}

export interface MonitoringConfig {
  failure_threshold: number;
  recovery_threshold: number;
  max_retries: number;
  retry_base_delay_ms: number;
  retry_max_delay_ms: number;
  circuit_breaker_threshold: number;
  circuit_breaker_cooldown_seconds: number;
  alert_cooldown_seconds: number;
  verify_ssl: boolean;
  follow_redirects: boolean;
  max_redirects: number;
}

export interface HealthCheckLog {
  id: string;
  endpoint_id: string;
  timestamp: string;
  status_code?: number | null;
  response_time_ms?: number | null;
  dns_time_ms?: number | null;
  connect_time_ms?: number | null;
  ttfb_ms?: number | null;
  is_success: boolean;
  failure_category: FailureCategory;
  attempt_count: number;
  resolved_ip?: string | null;
  error_message?: string | null;
}

export interface MonitorEndpoint {
  id: string;
  user_id: string;
  name: string;
  url: string;
  http_method: string;
  request_headers?: Record<string, string> | null;
  expected_status_code: number;
  check_interval_seconds: number;
  timeout_seconds: number;
  degraded_threshold_ms: number;
  is_active: boolean;
  current_status: EndpointStatus;
  last_latency_ms?: number | null;
  last_dns_ms?: number | null;
  last_connect_ms?: number | null;
  last_ttfb_ms?: number | null;
  last_status_code?: number | null;
  last_error_message?: string | null;
  last_failure_category: FailureCategory;
  last_checked_at?: string | null;
  next_check_at?: string | null;
  consecutive_failures: number;
  consecutive_successes: number;
  circuit_state: CircuitState;
  uptime_percentage_24h: number;
  created_at: string;
  updated_at: string;
  config?: MonitoringConfig | null;
  recent_logs?: HealthCheckLog[];
}

export interface EndpointCreatePayload {
  name: string;
  url: string;
  http_method: string;
  request_headers?: Record<string, string>;
  request_body?: string;
  expected_status_code: number;
  check_interval_seconds: number;
  timeout_seconds: number;
  degraded_threshold_ms: number;
  config?: Partial<MonitoringConfig>;
}

export interface EndpointUpdatePayload extends Partial<EndpointCreatePayload> {
  is_active?: boolean;
}

export interface LatencyPoint {
  timestamp: string;
  iso_timestamp: string;
  latency_ms: number;
  dns_time_ms?: number | null;
  connect_time_ms?: number | null;
  ttfb_ms?: number | null;
  status_code?: number | null;
  is_success: boolean;
}

export interface StatusDistributionItem {
  status_code: string;
  count: number;
}

export interface LatencyBucketItem {
  range_label: string;
  count: number;
}

export interface Incident {
  id: string;
  endpoint_id: string;
  user_id: string;
  endpoint_name?: string;
  endpoint_url?: string;
  status: IncidentStatus;
  severity: IncidentSeverity;
  alert_type: AlertType;
  title: string;
  message: string;
  failure_category: FailureCategory;
  failure_count: number;
  acknowledgement_note?: string | null;
  started_at: string;
  acknowledged_at?: string | null;
  resolved_at?: string | null;
  duration_seconds?: number | null;
}

export interface EndpointDetail {
  endpoint: MonitorEndpoint;
  latency_history: LatencyPoint[];
  uptime_percentage: number;
  total_checks: number;
  successful_checks: number;
  failed_checks: number;
  avg_latency_ms: number;
  min_latency_ms: number;
  max_latency_ms: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  p99_latency_ms: number;
  status_distribution: StatusDistributionItem[];
  latency_distribution: LatencyBucketItem[];
  recent_incidents: Incident[];
}

export interface DashboardSummary {
  total_endpoints: number;
  healthy_endpoints: number;
  degraded_endpoints: number;
  down_endpoints: number;
  pending_endpoints: number;
  global_uptime_24h: number;
  average_latency_ms: number;
  p95_latency_ms: number;
  active_incidents_count: number;
  open_incidents_count: number;
  acknowledged_incidents_count: number;
  total_checks_recorded: number;
}

export interface AvailabilityTrendPoint {
  bucket: string;
  uptime_pct: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  total_checks: number;
  failed_checks: number;
}

export interface EndpointComparisonItem {
  endpoint_id: string;
  name: string;
  current_status: EndpointStatus;
  uptime_24h: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  total_checks: number;
  incident_count: number;
}

export interface AnalyticsOverview {
  summary: DashboardSummary;
  trends: AvailabilityTrendPoint[];
  endpoint_comparison: EndpointComparisonItem[];
  status_distribution: StatusDistributionItem[];
}

export interface WorkerHealth {
  is_running: boolean;
  started_at?: string | null;
  last_heartbeat_at?: string | null;
  active_checks: number;
  concurrency_limit: number;
  total_checks_executed: number;
  total_failures: number;
  checks_per_minute: number;
  avg_check_duration_ms: number;
  active_websocket_connections: number;
  cpu_percent: number;
  memory_mb: number;
  extra: Record<string, any>;
}

export interface NotificationLog {
  id: string;
  endpoint_id?: string | null;
  incident_id?: string | null;
  channel: NotificationChannel;
  event_type: AlertType;
  recipient: string;
  subject: string;
  message: string;
  status: NotificationStatus;
  error_detail?: string | null;
  created_at: string;
}

export interface WsEventMessage {
  event: 'check_result' | 'incident_created' | 'incident_updated' | 'worker_health' | 'pong';
  data: Record<string, any>;
}
