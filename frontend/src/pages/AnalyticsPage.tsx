import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import { AnalyticsOverview } from '../types';
import { CardSkeleton } from '../components/Skeleton';
import { EndpointStatusBadge } from '../components/StatusBadge';

export const AnalyticsPage: React.FC<{ refreshTick: number }> = ({ refreshTick }) => {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [hours, setHours] = useState(24);
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const res = await api.getAnalyticsOverview(hours);
      setData(res);
    } catch (err: any) {
      addToast('error', 'Failed to load analytics', err.message);
    } finally {
      setLoading(false);
    }
  }, [hours, addToast]);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <CardSkeleton className="h-64" />
        <CardSkeleton className="h-64" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white">Performance Analytics</h1>
          <p className="text-xs text-slate-400">
            Cross-service availability trends, P95 latency profiles, and HTTP status breakdown
          </p>
        </div>

        <div className="flex bg-[#0f172a] border border-slate-800 rounded-xl p-1 text-xs font-mono self-start">
          {[6, 24, 72, 168].map((h) => (
            <button
              key={h}
              onClick={() => setHours(h)}
              className={`px-3 py-1.5 rounded-lg transition ${
                hours === h ? 'bg-emerald-600 text-slate-950 font-bold' : 'text-slate-400 hover:text-white'
              }`}
            >
              {h === 168 ? '7 Days' : `${h}h`}
            </button>
          ))}
        </div>
      </div>

      {/* Availability + Latency Trend Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
          <h2 className="text-sm font-bold text-white mb-4">Fleet Availability (%)</h2>
          <div className="h-60">
            {data && data.trends.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.trends}>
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
                    fill="#10b98133"
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs font-mono text-slate-500">
                No trend data for selected window.
              </div>
            )}
          </div>
        </div>

        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
          <h2 className="text-sm font-bold text-white mb-4">Latency Percentiles (Avg vs P95)</h2>
          <div className="h-60">
            {data && data.trends.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.trends}>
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
                  <Line type="monotone" dataKey="avg_latency_ms" name="Avg ms" stroke="#22d3ee" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="p95_latency_ms" name="P95 ms" stroke="#f59e0b" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs font-mono text-slate-500">
                No latency data for selected window.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Status Distribution */}
      <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
        <h2 className="text-sm font-bold text-white mb-4">HTTP Status & Error Breakdown</h2>
        <div className="h-52">
          {data && data.status_distribution.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.status_distribution}>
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
                <Bar dataKey="count" name="Occurrences" fill="#6366f1" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-full flex items-center justify-center text-xs font-mono text-slate-500">
              No check responses recorded yet.
            </div>
          )}
        </div>
      </div>

      {/* Endpoint Comparison Table */}
      <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
        <h2 className="text-sm font-bold text-white mb-4">Endpoint Reliability Comparison</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs font-mono">
            <thead className="text-[10px] text-slate-400 uppercase border-b border-slate-800">
              <tr>
                <th className="py-2 pr-4">Endpoint</th>
                <th className="py-2 pr-4">Status</th>
                <th className="py-2 pr-4">24h Uptime</th>
                <th className="py-2 pr-4">Avg Latency</th>
                <th className="py-2 pr-4">P95 Latency</th>
                <th className="py-2 pr-4">Checks</th>
                <th className="py-2">Incidents</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-900">
              {data?.endpoint_comparison.map((row) => (
                <tr
                  key={row.endpoint_id}
                  onClick={() => navigate(`/endpoints/${row.endpoint_id}`)}
                  className="hover:bg-slate-900/60 cursor-pointer transition"
                >
                  <td className="py-3 pr-4 font-sans font-semibold text-white">{row.name}</td>
                  <td className="py-3 pr-4">
                    <EndpointStatusBadge status={row.current_status} />
                  </td>
                  <td className="py-3 pr-4 text-emerald-400">{row.uptime_24h.toFixed(2)}%</td>
                  <td className="py-3 pr-4 text-cyan-400">{row.avg_latency_ms.toFixed(1)} ms</td>
                  <td className="py-3 pr-4 text-amber-400">{row.p95_latency_ms.toFixed(1)} ms</td>
                  <td className="py-3 pr-4 text-slate-300">{row.total_checks}</td>
                  <td className="py-3 text-slate-300">{row.incident_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
