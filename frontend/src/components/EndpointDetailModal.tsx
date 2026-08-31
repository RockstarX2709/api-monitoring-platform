import React, { useState, useEffect } from 'react';
import { EndpointDetail } from '../types';
import { api } from '../services/api';
import {
  X,
  Activity,
  Globe,
  Clock,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  RefreshCw,
  TrendingDown,
  TrendingUp,
  Sliders,
  Calendar
} from 'lucide-react';

interface EndpointDetailModalProps {
  endpointId: string | null;
  isOpen: boolean;
  onClose: () => void;
  onRefreshList: () => void;
}

export const EndpointDetailModal: React.FC<EndpointDetailModalProps> = ({
  endpointId,
  isOpen,
  onClose,
  onRefreshList,
}) => {
  const [detail, setDetail] = useState<EndpointDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    if (isOpen && endpointId) {
      loadDetail(endpointId);
    }
  }, [isOpen, endpointId]);

  const loadDetail = async (id: string) => {
    setLoading(true);
    try {
      const data = await api.getEndpointDetail(id, 24);
      setDetail(data);
    } catch (e) {
      console.error('Failed to load endpoint details:', e);
    } finally {
      setLoading(false);
    }
  };

  const handleManualCheck = async () => {
    if (!endpointId) return;
    setChecking(true);
    try {
      await api.triggerManualCheck(endpointId);
      await loadDetail(endpointId);
      onRefreshList();
    } finally {
      setChecking(false);
    }
  };

  if (!isOpen || !endpointId) return null;

  const endpoint = detail?.endpoint;
  const history = detail?.latency_history_24h || [];

  // Build SVG Points for Latency Area Chart
  const renderLatencyChart = () => {
    if (history.length === 0) {
      return (
        <div className="h-40 flex items-center justify-center text-xs text-slate-500 font-mono">
          No timeseries data recorded yet for this window.
        </div>
      );
    }

    const width = 600;
    const height = 150;
    const padding = 20;

    const maxLatency = Math.max(...history.map((h) => h.latency_ms), 100);
    const points = history.map((item, idx) => {
      const x = padding + (idx / Math.max(1, history.length - 1)) * (width - 2 * padding);
      const y = height - padding - (item.latency_ms / maxLatency) * (height - 2 * padding);
      return { x, y, ...item };
    });

    const pathD = `M ${points[0].x} ${points[0].y} ` + points.slice(1).map((p) => `L ${p.x} ${p.y}`).join(' ');
    const areaD = `${pathD} L ${points[points.length - 1].x} ${height - padding} L ${points[0].x} ${height - padding} Z`;

    return (
      <div className="relative w-full overflow-hidden bg-slate-950/70 border border-slate-800 rounded-2xl p-3">
        <div className="flex justify-between items-center text-[10px] font-mono text-slate-400 mb-2 px-1">
          <span>Response Latency Timeseries (Past 24 Hours)</span>
          <span className="text-emerald-400">Peak: {maxLatency.toFixed(0)} ms</span>
        </div>

        <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-36">
          <defs>
            <linearGradient id="latencyGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#10b981" stopOpacity="0.4" />
              <stop offset="100%" stopColor="#10b981" stopOpacity="0.0" />
            </linearGradient>
          </defs>

          {/* Grid lines */}
          <line x1={padding} y1={padding} x2={width - padding} y2={padding} stroke="#1e293b" strokeDasharray="3 3" />
          <line x1={padding} y1={height / 2} x2={width - padding} y2={height / 2} stroke="#1e293b" strokeDasharray="3 3" />
          <line x1={padding} y1={height - padding} x2={width - padding} y2={height - padding} stroke="#334155" />

          {/* Area & Line */}
          <path d={areaD} fill="url(#latencyGradient)" />
          <path d={pathD} fill="none" stroke="#10b981" strokeWidth="2.5" strokeLinecap="round" />

          {/* Points */}
          {points.map((p, idx) => (
            <circle
              key={idx}
              cx={p.x}
              cy={p.y}
              r={p.is_success ? 3 : 4.5}
              className={`${p.is_success ? 'fill-emerald-400' : 'fill-rose-500'} stroke-slate-950 stroke-2`}
            >
              <title>{`${p.timestamp} - ${p.latency_ms}ms (Status: ${p.status_code || 'Err'})`}</title>
            </circle>
          ))}
        </svg>

        <div className="flex justify-between text-[9px] font-mono text-slate-500 px-2 mt-1">
          <span>{history[0]?.timestamp || 'Oldest'}</span>
          <span>{history[history.length - 1]?.timestamp || 'Latest'}</span>
        </div>
      </div>
    );
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4 overflow-y-auto">
      <div className="bg-[#0f172a] border border-slate-800 rounded-3xl w-full max-w-3xl p-6 sm:p-7 shadow-2xl relative my-8 animate-in fade-in zoom-in-95 max-h-[90vh] flex flex-col">
        <button
          onClick={onClose}
          className="absolute top-5 right-5 p-1.5 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800 transition"
        >
          <X className="w-5 h-5" />
        </button>

        {loading || !endpoint ? (
          <div className="py-20 text-center text-slate-400 animate-pulse font-mono text-xs">
            Loading observability metrics...
          </div>
        ) : (
          <div className="flex-1 overflow-y-auto pr-1 space-y-5">
            {/* Header */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-800">
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-sky-950 text-sky-400 border border-sky-800">
                    {endpoint.http_method}
                  </span>
                  <h2 className="text-xl font-bold text-white">{endpoint.name}</h2>
                </div>
                <div className="flex items-center gap-1 text-xs text-slate-400 font-mono">
                  <Globe className="w-3.5 h-3.5 text-slate-500" />
                  <span>{endpoint.url}</span>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={handleManualCheck}
                  disabled={checking}
                  className="flex items-center gap-1.5 px-3.5 py-2 bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-bold rounded-xl text-xs shadow-md shadow-emerald-600/25 transition disabled:opacity-50"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${checking ? 'animate-spin' : ''}`} />
                  <span>Ping Now</span>
                </button>
              </div>
            </div>

            {/* Top Stat Gauges */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="bg-slate-950/60 border border-slate-800 rounded-2xl p-3 text-center">
                <span className="text-[10px] font-mono text-slate-400 uppercase block">24h Uptime</span>
                <span className="text-xl font-extrabold font-mono text-emerald-400">
                  {detail.uptime_percentage.toFixed(1)}%
                </span>
              </div>
              <div className="bg-slate-950/60 border border-slate-800 rounded-2xl p-3 text-center">
                <span className="text-[10px] font-mono text-slate-400 uppercase block">Avg Latency</span>
                <span className="text-xl font-extrabold font-mono text-cyan-400">
                  {detail.avg_latency_24h_ms.toFixed(0)} ms
                </span>
              </div>
              <div className="bg-slate-950/60 border border-slate-800 rounded-2xl p-3 text-center">
                <span className="text-[10px] font-mono text-slate-400 uppercase block">Min / Max</span>
                <span className="text-xs font-bold font-mono text-slate-200 block mt-1">
                  {detail.min_latency_24h_ms.toFixed(0)} / {detail.max_latency_24h_ms.toFixed(0)} ms
                </span>
              </div>
              <div className="bg-slate-950/60 border border-slate-800 rounded-2xl p-3 text-center">
                <span className="text-[10px] font-mono text-slate-400 uppercase block">24h Checks</span>
                <span className="text-xl font-extrabold font-mono text-indigo-400">
                  {detail.total_checks_24h}
                </span>
              </div>
            </div>

            {/* Latency Graph */}
            {renderLatencyChart()}

            {/* Recent Check Logs Table */}
            <div>
              <h3 className="text-xs font-bold text-slate-300 mb-2 uppercase font-mono flex items-center gap-1.5">
                <Activity className="w-3.5 h-3.5 text-emerald-400" />
                <span>Recent Health Check Logs</span>
              </h3>

              <div className="bg-slate-950/60 border border-slate-800 rounded-2xl overflow-hidden font-mono text-xs">
                <div className="grid grid-cols-12 gap-2 p-2.5 bg-slate-900 border-b border-slate-800 text-[10px] font-bold text-slate-400 uppercase">
                  <div className="col-span-4">Timestamp</div>
                  <div className="col-span-2">Status</div>
                  <div className="col-span-3">Latency</div>
                  <div className="col-span-3">Result</div>
                </div>

                <div className="divide-y divide-slate-900 max-h-48 overflow-y-auto">
                  {endpoint.recent_logs && endpoint.recent_logs.length > 0 ? (
                    endpoint.recent_logs.map((log) => (
                      <div key={log.id} className="grid grid-cols-12 gap-2 p-2.5 items-center hover:bg-slate-900/50">
                        <div className="col-span-4 text-slate-400">
                          {new Date(log.timestamp).toLocaleTimeString()}
                        </div>
                        <div className="col-span-2">
                          <span className={`px-1.5 py-0.5 rounded text-[10px] ${log.is_success ? 'bg-emerald-950 text-emerald-400' : 'bg-rose-950 text-rose-400'}`}>
                            {log.status_code || 'ERR'}
                          </span>
                        </div>
                        <div className="col-span-3 text-cyan-300">
                          {log.response_time_ms !== undefined && log.response_time_ms !== null ? `${log.response_time_ms.toFixed(0)} ms` : '--'}
                        </div>
                        <div className="col-span-3">
                          {log.is_success ? (
                            <span className="text-emerald-400 flex items-center gap-1">
                              <CheckCircle2 className="w-3 h-3" /> Pass
                            </span>
                          ) : (
                            <span className="text-rose-400 flex items-center gap-1 truncate" title={log.error_message || 'Failed'}>
                              <XCircle className="w-3 h-3" /> {log.error_message || 'Fail'}
                            </span>
                          )}
                        </div>
                      </div>
                    ))
                  ) : (
                    <div className="p-4 text-center text-slate-500 text-xs">
                      No logs available yet.
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
