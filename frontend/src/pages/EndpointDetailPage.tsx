import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  ArrowLeft,
  CheckCircle2,
  Edit3,
  Globe,
  RefreshCw,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import { EndpointDetail, HealthCheckLog } from '../types';
import { CardSkeleton, TableSkeleton } from '../components/Skeleton';
import {
  CircuitBadge,
  EndpointStatusBadge,
  IncidentStatusBadge,
  MethodBadge,
} from '../components/StatusBadge';

export const EndpointDetailPage: React.FC<{ refreshTick: number }> = ({ refreshTick }) => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { addToast } = useToast();

  const [hours, setHours] = useState(24);
  const [detail, setDetail] = useState<EndpointDetail | null>(null);
  const [logs, setLogs] = useState<HealthCheckLog[]>([]);
  const [logPage, setLogPage] = useState(1);
  const [logTotalPages, setLogTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [checking, setChecking] = useState(false);

  const load = useCallback(async () => {
    if (!id) return;
    try {
      const [detailData, logsPage] = await Promise.all([
        api.getEndpointDetail(id, hours),
        api.getEndpointLogs(id, logPage, 15),
      ]);
      setDetail(detailData);
      setLogs(logsPage.items);
      setLogTotalPages(logsPage.total_pages);
    } catch (err: any) {
      addToast('error', 'Failed to load endpoint', err.message);
    } finally {
      setLoading(false);
    }
  }, [id, hours, logPage, addToast]);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  const handleManualPing = async () => {
    if (!id) return;
    setChecking(true);
    try {
      const res = await api.triggerManualCheck(id);
      addToast(
        res.current_status === 'UP' ? 'success' : 'warning',
        `Probe complete: ${res.current_status}`,
        res.last_latency_ms ? `${res.last_latency_ms.toFixed(1)} ms` : undefined
      );
      await load();
    } catch (err: any) {
      addToast('error', 'Probe failed', err.message);
    } finally {
      setChecking(false);
    }
  };

  if (loading && !detail) {
    return (
      <div className="space-y-4">
        <CardSkeleton />
        <TableSkeleton rows={6} />
      </div>
    );
  }

  if (!detail) {
    return (
      <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-10 text-center">
        <p className="text-sm text-slate-300">Endpoint not found.</p>
        <button
          onClick={() => navigate('/endpoints')}
          className="mt-4 px-4 py-2 bg-slate-800 rounded-xl text-xs text-white"
        >
          Back to Endpoints
        </button>
      </div>
    );
  }

  const ep = detail.endpoint;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <button
            onClick={() => navigate('/endpoints')}
            className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-white mb-2"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Monitored APIs
          </button>
          <div className="flex items-center gap-2.5 flex-wrap">
            <MethodBadge method={ep.http_method} />
            <h1 className="text-xl font-bold text-white">{ep.name}</h1>
            <EndpointStatusBadge status={ep.current_status} />
            <CircuitBadge state={ep.circuit_state} />
          </div>
          <div className="flex items-center gap-1.5 text-xs font-mono text-slate-400 mt-1">
            <Globe className="w-3.5 h-3.5" />
            <span>{ep.url}</span>
          </div>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <div className="flex bg-slate-900 border border-slate-800 rounded-xl p-1 text-xs font-mono">
            {[1, 6, 24, 72, 168].map((h) => (
              <button
                key={h}
                onClick={() => setHours(h)}
                className={`px-2.5 py-1 rounded-lg transition ${
                  hours === h ? 'bg-emerald-600 text-slate-950 font-bold' : 'text-slate-400 hover:text-white'
                }`}
              >
                {h === 168 ? '7d' : `${h}h`}
              </button>
            ))}
          </div>

          <button
            onClick={() => navigate(`/endpoints/${ep.id}/edit`)}
            className="flex items-center gap-1.5 px-3 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-xl text-xs font-semibold"
          >
            <Edit3 className="w-3.5 h-3.5" /> Edit
          </button>

          <button
            onClick={handleManualPing}
            disabled={checking}
            className="flex items-center gap-1.5 px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-bold rounded-xl text-xs transition disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${checking ? 'animate-spin' : ''}`} />
            <span>Check Now</span>
          </button>
        </div>
      </div>

      {/* Percentile & Timing Breakdown Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3">
        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Uptime</span>
          <span className="text-xl font-extrabold font-mono text-emerald-400">
            {detail.uptime_percentage.toFixed(2)}%
          </span>
        </div>
        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">P50 / Avg</span>
          <span className="text-xl font-extrabold font-mono text-cyan-400">
            {detail.p50_latency_ms.toFixed(0)} ms
          </span>
        </div>
        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">P95 / P99</span>
          <span className="text-sm font-bold font-mono text-amber-400 mt-1 block">
            {detail.p95_latency_ms.toFixed(0)} / {detail.p99_latency_ms.toFixed(0)} ms
          </span>
        </div>
        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Last DNS</span>
          <span className="text-xl font-extrabold font-mono text-slate-200">
            {ep.last_dns_ms != null ? `${ep.last_dns_ms.toFixed(1)}ms` : 'Pooled'}
          </span>
        </div>
        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Last TTFB</span>
          <span className="text-xl font-extrabold font-mono text-indigo-300">
            {ep.last_ttfb_ms != null ? `${ep.last_ttfb_ms.toFixed(0)}ms` : '--'}
          </span>
        </div>
        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Checks</span>
          <span className="text-sm font-bold font-mono text-slate-200 mt-1 block">
            {detail.successful_checks} ok / {detail.failed_checks} fail
          </span>
        </div>
      </div>

      {/* Latency Timeseries */}
      <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
        <h2 className="text-sm font-bold text-white mb-4">Response Latency Timeseries</h2>
        {detail.latency_history.length === 0 ? (
          <div className="h-56 flex items-center justify-center text-xs font-mono text-slate-500">
            No checks recorded in this time window.
          </div>
        ) : (
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={detail.latency_history}>
                <defs>
                  <linearGradient id="epLatGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#22d3ee" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#22d3ee" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="timestamp" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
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
                  dataKey="latency_ms"
                  name="Total Latency (ms)"
                  stroke="#22d3ee"
                  fill="url(#epLatGrad)"
                  strokeWidth={2}
                />
                <Area
                  type="monotone"
                  dataKey="ttfb_ms"
                  name="TTFB (ms)"
                  stroke="#10b981"
                  fillOpacity={0}
                  strokeWidth={1.5}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Distributions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
          <h2 className="text-sm font-bold text-white mb-4">Latency Distribution</h2>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={detail.latency_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="range_label" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    fontSize: '12px',
                    borderRadius: '10px',
                  }}
                />
                <Bar dataKey="count" name="Checks" fill="#10b981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
          <h2 className="text-sm font-bold text-white mb-4">HTTP Status / Failure Distribution</h2>
          {detail.status_distribution.length === 0 ? (
            <div className="h-52 flex items-center justify-center text-xs font-mono text-slate-500">
              No status samples yet.
            </div>
          ) : (
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={detail.status_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="status_code" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0f172a',
                      borderColor: '#334155',
                      fontSize: '12px',
                      borderRadius: '10px',
                    }}
                  />
                  <Bar dataKey="count" name="Responses" fill="#6366f1" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Incident Timeline */}
      <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
        <h2 className="text-sm font-bold text-white flex items-center gap-2 mb-4">
          <ShieldAlert className="w-4 h-4 text-rose-400" />
          <span>Endpoint Incident Timeline</span>
        </h2>
        {detail.recent_incidents.length === 0 ? (
          <p className="text-xs text-slate-400 font-mono">No incidents recorded for this endpoint.</p>
        ) : (
          <div className="space-y-2.5">
            {detail.recent_incidents.map((inc) => (
              <div
                key={inc.id}
                className="p-3.5 rounded-xl bg-slate-900/70 border border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <IncidentStatusBadge status={inc.status} />
                    <span className="text-xs font-semibold text-white">{inc.title}</span>
                  </div>
                  <p className="text-xs text-slate-400 mt-1">{inc.message}</p>
                </div>
                <div className="text-[11px] font-mono text-slate-400 sm:text-right shrink-0">
                  <div>Started: {new Date(inc.started_at).toLocaleString()}</div>
                  {inc.duration_seconds != null && (
                    <div className="text-emerald-400">Duration: {inc.duration_seconds.toFixed(1)}s</div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Paginated Monitoring History */}
      <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-bold text-white">Monitoring Check History</h2>
          <div className="flex items-center gap-2 text-xs font-mono">
            <button
              disabled={logPage <= 1}
              onClick={() => setLogPage((p) => Math.max(1, p - 1))}
              className="px-2.5 py-1 rounded-lg bg-slate-800 disabled:opacity-40 text-slate-200"
            >
              Prev
            </button>
            <span className="text-slate-400">
              Page {logPage} / {logTotalPages}
            </span>
            <button
              disabled={logPage >= logTotalPages}
              onClick={() => setLogPage((p) => p + 1)}
              className="px-2.5 py-1 rounded-lg bg-slate-800 disabled:opacity-40 text-slate-200"
            >
              Next
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs font-mono">
            <thead className="text-[10px] text-slate-400 uppercase border-b border-slate-800">
              <tr>
                <th className="py-2 pr-3">Timestamp</th>
                <th className="py-2 pr-3">Result</th>
                <th className="py-2 pr-3">Code</th>
                <th className="py-2 pr-3">Total</th>
                <th className="py-2 pr-3">DNS / Connect / TTFB</th>
                <th className="py-2 pr-3">Attempts</th>
                <th className="py-2">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-900">
              {logs.map((log) => (
                <tr key={log.id} className="hover:bg-slate-900/40">
                  <td className="py-2.5 pr-3 text-slate-300">
                    {new Date(log.timestamp).toLocaleString()}
                  </td>
                  <td className="py-2.5 pr-3">
                    {log.is_success ? (
                      <span className="inline-flex items-center gap-1 text-emerald-400">
                        <CheckCircle2 className="w-3.5 h-3.5" /> PASS
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-rose-400">
                        <XCircle className="w-3.5 h-3.5" /> {log.failure_category}
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 pr-3 text-slate-200">{log.status_code ?? 'ERR'}</td>
                  <td className="py-2.5 pr-3 text-cyan-400">
                    {log.response_time_ms != null ? `${log.response_time_ms.toFixed(1)} ms` : '--'}
                  </td>
                  <td className="py-2.5 pr-3 text-slate-400">
                    {log.dns_time_ms != null ? `${log.dns_time_ms.toFixed(1)}` : '0'} /{' '}
                    {log.connect_time_ms != null ? `${log.connect_time_ms.toFixed(1)}` : '0'} /{' '}
                    {log.ttfb_ms != null ? `${log.ttfb_ms.toFixed(1)}` : '--'} ms
                  </td>
                  <td className="py-2.5 pr-3 text-slate-300">{log.attempt_count}</td>
                  <td className="py-2.5 text-slate-400 max-w-xs truncate" title={log.error_message || ''}>
                    {log.error_message || (log.resolved_ip ? `IP ${log.resolved_ip}` : 'OK')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
