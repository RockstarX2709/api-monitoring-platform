import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Cpu,
  Plus,
  RefreshCw,
  Server,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import {
  AnalyticsOverview,
  Incident,
  MonitorEndpoint,
  WorkerHealth,
} from '../types';
import { CardSkeleton } from '../components/Skeleton';
import {
  EndpointStatusBadge,
  IncidentStatusBadge,
  MethodBadge,
} from '../components/StatusBadge';

interface DashboardPageProps {
  overview: AnalyticsOverview | null;
  endpoints: MonitorEndpoint[];
  incidents: Incident[];
  workerHealth: WorkerHealth | null;
  loading: boolean;
  error: string | null;
  onRefresh: () => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({
  overview,
  endpoints,
  incidents,
  workerHealth,
  loading,
  error,
  onRefresh,
}) => {
  const navigate = useNavigate();
  const summary = overview?.summary;
  const trends = overview?.trends || [];

  if (loading && !summary) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <CardSkeleton key={i} />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <CardSkeleton className="h-72" />
          <CardSkeleton className="h-72" />
        </div>
      </div>
    );
  }

  if (error && !summary) {
    return (
      <div className="bg-rose-950/30 border border-rose-800/60 rounded-2xl p-8 text-center">
        <XCircle className="w-10 h-10 text-rose-400 mx-auto mb-2" />
        <h3 className="text-base font-bold text-white">Failed to load dashboard</h3>
        <p className="text-xs text-rose-300 mt-1 mb-4">{error}</p>
        <button
          onClick={onRefresh}
          className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-white rounded-xl text-xs font-semibold"
        >
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white">System Observability</h1>
          <p className="text-xs text-slate-400">
            Real-time availability, latency percentiles, and active incident telemetry
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={onRefresh}
            className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs font-semibold transition"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Refresh</span>
          </button>
          <button
            onClick={() => navigate('/endpoints/new')}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-bold text-xs transition"
          >
            <Plus className="w-3.5 h-3.5 stroke-[2.5]" />
            <span>Monitor API</span>
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4 flex items-center justify-between">
          <div>
            <span className="text-[11px] font-mono uppercase text-slate-400 block">Monitored APIs</span>
            <span className="text-2xl font-extrabold text-white mt-1 block">
              {summary?.total_endpoints ?? 0}
            </span>
            <div className="flex items-center gap-2 mt-1.5 text-[11px] font-mono">
              <span className="text-emerald-400">{summary?.healthy_endpoints ?? 0} UP</span>
              <span className="text-amber-400">{summary?.degraded_endpoints ?? 0} DEG</span>
              <span className="text-rose-400">{summary?.down_endpoints ?? 0} DOWN</span>
            </div>
          </div>
          <div className="w-11 h-11 rounded-xl bg-indigo-500/10 border border-indigo-500/30 text-indigo-400 flex items-center justify-center">
            <Server className="w-5 h-5" />
          </div>
        </div>

        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4 flex items-center justify-between">
          <div>
            <span className="text-[11px] font-mono uppercase text-slate-400 block">24h Overall Uptime</span>
            <span className="text-2xl font-extrabold text-white mt-1 block">
              {(summary?.global_uptime_24h ?? 100).toFixed(2)}%
            </span>
            <span className="text-[11px] font-mono text-slate-400 mt-1.5 block">
              {summary?.total_checks_recorded ?? 0} checks recorded
            </span>
          </div>
          <div className="w-11 h-11 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 flex items-center justify-center">
            <CheckCircle2 className="w-5 h-5" />
          </div>
        </div>

        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4 flex items-center justify-between">
          <div>
            <span className="text-[11px] font-mono uppercase text-slate-400 block">Avg / P95 Latency</span>
            <span className="text-2xl font-extrabold text-white mt-1 block">
              {(summary?.average_latency_ms ?? 0).toFixed(0)}{' '}
              <span className="text-sm font-normal text-slate-400">ms</span>
            </span>
            <span className="text-[11px] font-mono text-cyan-400 mt-1.5 block">
              P95: {(summary?.p95_latency_ms ?? 0).toFixed(0)} ms
            </span>
          </div>
          <div className="w-11 h-11 rounded-xl bg-cyan-500/10 border border-cyan-500/30 text-cyan-400 flex items-center justify-center">
            <Clock className="w-5 h-5" />
          </div>
        </div>

        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4 flex items-center justify-between">
          <div>
            <span className="text-[11px] font-mono uppercase text-slate-400 block">Active Incidents</span>
            <span
              className={`text-2xl font-extrabold mt-1 block ${
                (summary?.active_incidents_count ?? 0) > 0 ? 'text-rose-400' : 'text-white'
              }`}
            >
              {summary?.active_incidents_count ?? 0}
            </span>
            <span className="text-[11px] font-mono text-slate-400 mt-1.5 block">
              {summary?.open_incidents_count ?? 0} Open • {summary?.acknowledged_incidents_count ?? 0} Ack
            </span>
          </div>
          <div
            className={`w-11 h-11 rounded-xl border flex items-center justify-center ${
              (summary?.active_incidents_count ?? 0) > 0
                ? 'bg-rose-500/10 border-rose-500/30 text-rose-400'
                : 'bg-slate-800 border-slate-700 text-slate-400'
            }`}
          >
            {(summary?.active_incidents_count ?? 0) > 0 ? (
              <AlertTriangle className="w-5 h-5" />
            ) : (
              <ShieldAlert className="w-5 h-5 text-emerald-400" />
            )}
          </div>
        </div>
      </div>

      {/* Worker Health Telemetry Bar */}
      {workerHealth && (
        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl px-4 py-3 flex flex-wrap items-center justify-between gap-4 text-xs font-mono">
          <div className="flex items-center gap-2">
            <Cpu className="w-4 h-4 text-emerald-400" />
            <span className="text-slate-300 font-semibold">Poller Worker:</span>
            <span className={workerHealth.is_running ? 'text-emerald-400' : 'text-amber-400'}>
              {workerHealth.is_running ? 'RUNNING' : 'STOPPED'}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-5 text-slate-400">
            <span>
              Active: <strong className="text-white">{workerHealth.active_checks}</strong>/{workerHealth.concurrency_limit}
            </span>
            <span>
              Rate: <strong className="text-white">{workerHealth.checks_per_minute}</strong> checks/min
            </span>
            <span>
              Avg Duration: <strong className="text-cyan-400">{workerHealth.avg_check_duration_ms} ms</strong>
            </span>
            <span>
              CPU: <strong className="text-white">{workerHealth.cpu_percent}%</strong>
            </span>
            <span>
              RAM: <strong className="text-white">{workerHealth.memory_mb} MB</strong>
            </span>
          </div>
        </div>
      )}

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-bold text-white">Availability Trend (24h)</h2>
            <span className="text-[11px] font-mono text-emerald-400">Uptime %</span>
          </div>
          {trends.length === 0 ? (
            <div className="h-56 flex items-center justify-center text-xs font-mono text-slate-500">
              No availability buckets recorded in the past 24 hours yet.
            </div>
          ) : (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trends}>
                  <defs>
                    <linearGradient id="uptimeGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10b981" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="bucket" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0f172a',
                      borderColor: '#334155',
                      fontSize: '12px',
                      borderRadius: '10px',
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="uptime_pct"
                    name="Uptime %"
                    stroke="#10b981"
                    fill="url(#uptimeGrad)"
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-bold text-white">Response Time Trend (24h)</h2>
            <span className="text-[11px] font-mono text-cyan-400">Avg vs P95 (ms)</span>
          </div>
          {trends.length === 0 ? (
            <div className="h-56 flex items-center justify-center text-xs font-mono text-slate-500">
              No latency measurements recorded in the past 24 hours yet.
            </div>
          ) : (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="bucket" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0f172a',
                      borderColor: '#334155',
                      fontSize: '12px',
                      borderRadius: '10px',
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="avg_latency_ms"
                    name="Avg (ms)"
                    stroke="#22d3ee"
                    strokeWidth={2}
                    dot={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="p95_latency_ms"
                    name="P95 (ms)"
                    stroke="#f59e0b"
                    strokeWidth={2}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Bottom Split: Monitored Endpoints Snapshot + Recent Incidents */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-bold text-white flex items-center gap-2">
              <Activity className="w-4 h-4 text-emerald-400" />
              <span>Endpoint Health Status</span>
            </h2>
            <Link
              to="/endpoints"
              className="text-xs text-emerald-400 hover:text-emerald-300 flex items-center gap-1 font-semibold"
            >
              <span>Manage all</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {endpoints.length === 0 ? (
            <div className="py-10 text-center">
              <p className="text-xs text-slate-400 mb-3">No monitored endpoints configured yet.</p>
              <button
                onClick={() => navigate('/endpoints/new')}
                className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-bold rounded-xl text-xs"
              >
                Add First API
              </button>
            </div>
          ) : (
            <div className="divide-y divide-slate-800/80">
              {endpoints.slice(0, 6).map((ep) => (
                <div
                  key={ep.id}
                  onClick={() => navigate(`/endpoints/${ep.id}`)}
                  className="py-3 flex items-center justify-between gap-3 hover:bg-slate-900/50 px-2 rounded-xl cursor-pointer transition"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <MethodBadge method={ep.http_method} />
                      <span className="text-xs font-semibold text-white truncate">{ep.name}</span>
                    </div>
                    <p className="text-[11px] font-mono text-slate-400 truncate mt-0.5">{ep.url}</p>
                  </div>

                  <div className="flex items-center gap-4 shrink-0">
                    <div className="hidden sm:block text-right font-mono">
                      <div className="text-xs text-cyan-400">
                        {ep.last_latency_ms !== null && ep.last_latency_ms !== undefined
                          ? `${ep.last_latency_ms.toFixed(0)} ms`
                          : '--'}
                      </div>
                      <div className="text-[10px] text-slate-500">
                        {ep.uptime_percentage_24h.toFixed(1)}% uptime
                      </div>
                    </div>
                    <EndpointStatusBadge status={ep.current_status} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-bold text-white flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-rose-400" />
              <span>Recent Incidents</span>
            </h2>
            <Link
              to="/incidents"
              className="text-xs text-emerald-400 hover:text-emerald-300 flex items-center gap-1 font-semibold"
            >
              <span>View all</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {incidents.length === 0 ? (
            <div className="py-10 text-center">
              <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto mb-2 opacity-80" />
              <p className="text-xs font-semibold text-white">All Systems Operational</p>
              <p className="text-[11px] text-slate-400 mt-1">No incidents recorded.</p>
            </div>
          ) : (
            <div className="space-y-2.5">
              {incidents.slice(0, 5).map((inc) => (
                <div
                  key={inc.id}
                  onClick={() => navigate('/incidents')}
                  className="p-3 rounded-xl bg-slate-900/70 border border-slate-800 hover:border-slate-700 cursor-pointer transition"
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-xs font-semibold text-white truncate">
                      {inc.endpoint_name || inc.title}
                    </span>
                    <IncidentStatusBadge status={inc.status} />
                  </div>
                  <p className="text-[11px] text-slate-400 line-clamp-2">{inc.message}</p>
                  <div className="text-[10px] font-mono text-slate-500 mt-1.5">
                    {new Date(inc.started_at).toLocaleString()}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
