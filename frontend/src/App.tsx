import React, { useCallback, useEffect, useState } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './context/AuthContext';
import { useToast } from './context/ToastContext';
import { useWebSocket } from './hooks/useWebSocket';
import { api } from './services/api';
import {
  AnalyticsOverview,
  Incident,
  MonitorEndpoint,
  WorkerHealth,
  WsEventMessage,
} from './types';
import { AuthPage } from './components/AuthPage';
import { Layout } from './components/Layout';
import { DashboardPage } from './pages/DashboardPage';
import { EndpointsPage } from './pages/EndpointsPage';
import { AddEditEndpointPage } from './pages/AddEditEndpointPage';
import { EndpointDetailPage } from './pages/EndpointDetailPage';
import { IncidentsPage } from './pages/IncidentsPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { NotificationSettingsPage } from './pages/NotificationSettingsPage';
import { AccountSettingsPage } from './pages/AccountSettingsPage';

export const App: React.FC = () => {
  const { user, token, isLoading } = useAuth();
  const { addToast } = useToast();

  const [endpoints, setEndpoints] = useState<MonitorEndpoint[]>([]);
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [workerHealth, setWorkerHealth] = useState<WorkerHealth | null>(null);
  const [loadingData, setLoadingData] = useState(false);
  const [dataError, setDataError] = useState<string | null>(null);
  const [refreshTick, setRefreshTick] = useState(0);

  const loadWorkspaceData = useCallback(async () => {
    if (!user) return;
    setLoadingData(true);
    setDataError(null);
    try {
      const [epRes, ovRes, incRes, whRes] = await Promise.all([
        api.listEndpoints({ page: 1, page_size: 100 }),
        api.getAnalyticsOverview(24),
        api.listIncidents({ page: 1, page_size: 20 }),
        api.getWorkerHealth(),
      ]);
      setEndpoints(epRes.items);
      setOverview(ovRes);
      setIncidents(incRes.items);
      setWorkerHealth(whRes);
    } catch (err: any) {
      setDataError(err.message || 'Failed to load observability data');
    } finally {
      setLoadingData(false);
    }
  }, [user]);

  useEffect(() => {
    if (user) {
      loadWorkspaceData();
    } else {
      setEndpoints([]);
      setOverview(null);
      setIncidents([]);
      setWorkerHealth(null);
    }
  }, [user, loadWorkspaceData]);

  const handleWsMessage = useCallback(
    (msg: WsEventMessage) => {
      if (msg.event === 'worker_health') {
        setWorkerHealth(msg.data as unknown as WorkerHealth);
        return;
      }

      if (msg.event === 'check_result') {
        const d = msg.data;
        setEndpoints((prev) =>
          prev.map((ep) =>
            ep.id === d.endpoint_id
              ? {
                  ...ep,
                  current_status: d.status,
                  last_latency_ms: d.latency_ms,
                  last_dns_ms: d.dns_time_ms,
                  last_connect_ms: d.connect_time_ms,
                  last_ttfb_ms: d.ttfb_ms,
                  last_status_code: d.status_code,
                  last_error_message: d.error_message,
                  last_failure_category: d.failure_category,
                  last_checked_at: d.checked_at,
                  uptime_percentage_24h: d.uptime_24h,
                  circuit_state: d.circuit_state,
                }
              : ep
          )
        );
        setRefreshTick((t) => t + 1);
        loadWorkspaceData();
        return;
      }

      if (msg.event === 'incident_created') {
        addToast('error', `Incident Opened: ${msg.data.endpoint_name || msg.data.title}`);
        setRefreshTick((t) => t + 1);
        loadWorkspaceData();
        return;
      }

      if (msg.event === 'incident_updated') {
        if (msg.data.status === 'RESOLVED') {
          addToast('success', `Service Recovered: ${msg.data.endpoint_name || 'Endpoint'}`);
        }
        setRefreshTick((t) => t + 1);
        loadWorkspaceData();
      }
    },
    [addToast, loadWorkspaceData]
  );

  const wsState = useWebSocket(token, handleWsMessage);

  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#0b0f19] flex items-center justify-center text-xs font-mono text-slate-400">
        Initializing API Pulse...
      </div>
    );
  }

  if (!user) {
    return <AuthPage />;
  }

  const openIncidentsCount = overview?.summary.open_incidents_count ?? 0;

  return (
    <Routes>
      <Route
        element={
          <Layout
            wsState={wsState}
            workerHealth={workerHealth}
            openIncidentsCount={openIncidentsCount}
          />
        }
      >
        <Route
          path="/"
          element={
            <DashboardPage
              overview={overview}
              endpoints={endpoints}
              incidents={incidents}
              workerHealth={workerHealth}
              loading={loadingData}
              error={dataError}
              onRefresh={loadWorkspaceData}
            />
          }
        />
        <Route
          path="/endpoints"
          element={
            <EndpointsPage
              endpoints={endpoints}
              loading={loadingData}
              onRefresh={loadWorkspaceData}
            />
          }
        />
        <Route
          path="/endpoints/new"
          element={<AddEditEndpointPage onSaved={loadWorkspaceData} />}
        />
        <Route
          path="/endpoints/:id/edit"
          element={<AddEditEndpointPage onSaved={loadWorkspaceData} />}
        />
        <Route
          path="/endpoints/:id"
          element={<EndpointDetailPage refreshTick={refreshTick} />}
        />
        <Route
          path="/incidents"
          element={
            <IncidentsPage refreshTick={refreshTick} onChanged={loadWorkspaceData} />
          }
        />
        <Route
          path="/analytics"
          element={<AnalyticsPage refreshTick={refreshTick} />}
        />
        <Route path="/settings/notifications" element={<NotificationSettingsPage />} />
        <Route path="/settings/account" element={<AccountSettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
};
