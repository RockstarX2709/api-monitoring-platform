import {
  AnalyticsOverview,
  AuthResponse,
  DashboardSummary,
  EndpointCreatePayload,
  EndpointDetail,
  EndpointStatus,
  EndpointUpdatePayload,
  HealthCheckLog,
  Incident,
  IncidentStatus,
  MonitorEndpoint,
  NotificationChannel,
  NotificationLog,
  PaginatedResponse,
  User,
  UserPreference,
  WorkerHealth,
} from '../types';

const API_BASE = '/api/v1';

function getAuthHeaders(): HeadersInit {
  const token = localStorage.getItem('api_monitor_token');
  return {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...getAuthHeaders(),
      ...(init?.headers || {}),
    },
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === 'string') {
        message = body.detail;
      } else if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
        message = body.detail[0].msg;
      }
    } catch {
      // ignore json parse failure
    }
    throw new Error(message);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json();
}

export const api = {
  // Auth
  login(email: string, password: string): Promise<AuthResponse> {
    return request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  },

  register(email: string, password: string, fullName?: string): Promise<AuthResponse> {
    return request('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password, full_name: fullName }),
    });
  },

  demoLogin(): Promise<AuthResponse> {
    return request('/auth/demo', { method: 'POST' });
  },

  getMe(): Promise<User> {
    return request('/auth/me');
  },

  updateMe(fullName: string): Promise<User> {
    return request('/auth/me', {
      method: 'PATCH',
      body: JSON.stringify({ full_name: fullName }),
    });
  },

  changePassword(currentPassword: string, newPassword: string): Promise<{ message: string }> {
    return request('/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    });
  },

  // Endpoints
  listEndpoints(params?: {
    search?: string;
    status?: EndpointStatus;
    is_active?: boolean;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<MonitorEndpoint>> {
    const q = new URLSearchParams();
    if (params?.search) q.set('search', params.search);
    if (params?.status) q.set('status', params.status);
    if (params?.is_active !== undefined) q.set('is_active', String(params.is_active));
    if (params?.page) q.set('page', String(params.page));
    if (params?.page_size) q.set('page_size', String(params.page_size));
    const qs = q.toString();
    return request(`/endpoints${qs ? `?${qs}` : ''}`);
  },

  createEndpoint(payload: EndpointCreatePayload): Promise<MonitorEndpoint> {
    return request('/endpoints', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getEndpointDetail(id: string, hours = 24): Promise<EndpointDetail> {
    return request(`/endpoints/${id}?hours=${hours}`);
  },

  getEndpointLogs(id: string, page = 1, pageSize = 20): Promise<PaginatedResponse<HealthCheckLog>> {
    return request(`/endpoints/${id}/logs?page=${page}&page_size=${pageSize}`);
  },

  updateEndpoint(id: string, payload: EndpointUpdatePayload): Promise<MonitorEndpoint> {
    return request(`/endpoints/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  deleteEndpoint(id: string): Promise<void> {
    return request(`/endpoints/${id}`, { method: 'DELETE' });
  },

  triggerManualCheck(id: string): Promise<MonitorEndpoint> {
    return request(`/endpoints/${id}/check`, { method: 'POST' });
  },

  // Incidents
  listIncidents(params?: {
    status?: IncidentStatus;
    endpoint_id?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<Incident>> {
    const q = new URLSearchParams();
    if (params?.status) q.set('status', params.status);
    if (params?.endpoint_id) q.set('endpoint_id', params.endpoint_id);
    if (params?.page) q.set('page', String(params.page));
    if (params?.page_size) q.set('page_size', String(params.page_size));
    const qs = q.toString();
    return request(`/incidents${qs ? `?${qs}` : ''}`);
  },

  acknowledgeIncident(id: string, note?: string): Promise<Incident> {
    return request(`/incidents/${id}/acknowledge`, {
      method: 'POST',
      body: JSON.stringify({ note: note || undefined }),
    });
  },

  resolveIncident(id: string, note?: string): Promise<Incident> {
    return request(`/incidents/${id}/resolve`, {
      method: 'POST',
      body: JSON.stringify({ note: note || undefined }),
    });
  },

  // Analytics & Worker Health
  getDashboardSummary(): Promise<DashboardSummary> {
    return request('/analytics/summary');
  },

  getAnalyticsOverview(hours = 24): Promise<AnalyticsOverview> {
    return request(`/analytics/overview?hours=${hours}`);
  },

  getWorkerHealth(): Promise<WorkerHealth> {
    return request('/analytics/worker-health');
  },

  // Notifications
  getPreferences(): Promise<UserPreference> {
    return request('/notifications/preferences');
  },

  updatePreferences(payload: UserPreference): Promise<UserPreference> {
    return request('/notifications/preferences', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  listNotificationLogs(page = 1, pageSize = 20): Promise<PaginatedResponse<NotificationLog>> {
    return request(`/notifications/logs?page=${page}&page_size=${pageSize}`);
  },

  sendTestNotification(channel: NotificationChannel): Promise<NotificationLog> {
    return request('/notifications/test', {
      method: 'POST',
      body: JSON.stringify({ channel }),
    });
  },
};
