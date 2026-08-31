import {
  AuthResponse,
  DashboardSummary,
  EndpointDetail,
  IncidentAlert,
  MonitorEndpoint,
  User,
} from '../types';

const API_BASE = '/api/v1';

function getAuthHeaders(): HeadersInit {
  const token = localStorage.getItem('api_monitor_token');
  return {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

export const api = {
  // Auth
  async login(email: string, password: string): Promise<AuthResponse> {
    const res = await fetch(`${API_BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Login failed' }));
      throw new Error(err.detail || 'Login failed');
    }
    return res.json();
  },

  async register(email: string, password: string, fullName?: string): Promise<AuthResponse> {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password, full_name: fullName }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Registration failed' }));
      throw new Error(err.detail || 'Registration failed');
    }
    return res.json();
  },

  async demoLogin(): Promise<AuthResponse> {
    const res = await fetch(`${API_BASE}/auth/demo`, {
      method: 'POST',
    });
    if (!res.ok) throw new Error('Demo login failed');
    return res.json();
  },

  async getMe(): Promise<User> {
    const res = await fetch(`${API_BASE}/auth/me`, {
      headers: getAuthHeaders(),
    });
    if (!res.ok) throw new Error('Failed to fetch user profile');
    return res.json();
  },

  // Endpoints
  async listEndpoints(): Promise<MonitorEndpoint[]> {
    const res = await fetch(`${API_BASE}/endpoints`, {
      headers: getAuthHeaders(),
    });
    if (!res.ok) throw new Error('Failed to fetch endpoints');
    return res.json();
  },

  async createEndpoint(data: {
    name: string;
    url: string;
    http_method?: string;
    expected_status_code?: number;
    check_interval_seconds?: number;
    timeout_seconds?: number;
  }): Promise<MonitorEndpoint> {
    const res = await fetch(`${API_BASE}/endpoints`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Failed to create endpoint' }));
      throw new Error(err.detail || 'Failed to create endpoint');
    }
    return res.json();
  },

  async getEndpointDetail(id: string, hours = 24): Promise<EndpointDetail> {
    const res = await fetch(`${API_BASE}/endpoints/${id}?hours=${hours}`, {
      headers: getAuthHeaders(),
    });
    if (!res.ok) throw new Error('Failed to fetch endpoint details');
    return res.json();
  },

  async deleteEndpoint(id: string): Promise<void> {
    const res = await fetch(`${API_BASE}/endpoints/${id}`, {
      method: 'DELETE',
      headers: getAuthHeaders(),
    });
    if (!res.ok) throw new Error('Failed to delete endpoint');
  },

  async triggerManualCheck(id: string): Promise<MonitorEndpoint> {
    const res = await fetch(`${API_BASE}/endpoints/${id}/check`, {
      method: 'POST',
      headers: getAuthHeaders(),
    });
    if (!res.ok) throw new Error('Failed to trigger manual check');
    return res.json();
  },

  // Analytics & Summary
  async getDashboardSummary(): Promise<DashboardSummary> {
    const res = await fetch(`${API_BASE}/analytics/summary`);
    if (!res.ok) throw new Error('Failed to fetch summary');
    return res.json();
  },

  // Alerts
  async listAlerts(resolved?: boolean): Promise<IncidentAlert[]> {
    const url = resolved !== undefined ? `${API_BASE}/alerts?resolved=${resolved}` : `${API_BASE}/alerts`;
    const res = await fetch(url);
    if (!res.ok) throw new Error('Failed to fetch alerts');
    return res.json();
  },
};
