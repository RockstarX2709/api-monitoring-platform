export type EndpointStatus = 'UP' | 'DOWN' | 'DEGRADED' | 'PENDING';
export type AlertType = 'DOWN' | 'DEGRADED' | 'RECOVERED';

export interface User {
  id: string;
  email: string;
  full_name?: string;
  is_active: boolean;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface HealthCheckLog {
  id: string;
  timestamp: string;
  status_code?: number;
  response_time_ms?: number;
  is_success: boolean;
  error_message?: string;
}

export interface MonitorEndpoint {
  id: string;
  user_id?: string;
  name: string;
  url: string;
  http_method: string;
  expected_status_code: number;
  check_interval_seconds: number;
  timeout_seconds: number;
  is_active: boolean;
  current_status: EndpointStatus;
  last_latency_ms?: number;
  last_status_code?: number;
  last_error_message?: string;
  last_checked_at?: string;
  uptime_percentage_24h: number;
  created_at: string;
  recent_logs?: HealthCheckLog[];
}

export interface LatencyPoint {
  timestamp: string;
  latency_ms: number;
  status_code?: number;
  is_success: boolean;
}

export interface EndpointDetail {
  endpoint: MonitorEndpoint;
  latency_history_24h: LatencyPoint[];
  uptime_percentage: number;
  total_checks_24h: number;
  avg_latency_24h_ms: number;
  min_latency_24h_ms: number;
  max_latency_24h_ms: number;
}

export interface DashboardSummary {
  total_endpoints: number;
  healthy_endpoints: number;
  degraded_endpoints: number;
  down_endpoints: number;
  global_uptime_24h: number;
  average_latency_ms: number;
  active_incidents_count: number;
  total_checks_recorded: number;
}

export interface IncidentAlert {
  id: string;
  endpoint_id: string;
  endpoint_name?: string;
  endpoint_url?: string;
  alert_type: AlertType;
  message: string;
  resolved: boolean;
  started_at: string;
  resolved_at?: string;
}
