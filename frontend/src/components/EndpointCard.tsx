import React, { useState } from 'react';
import { MonitorEndpoint } from '../types';
import {
  Activity,
  Globe,
  Clock,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Play,
  Trash2,
  ExternalLink,
  ChevronRight,
  RefreshCw,
  Zap
} from 'lucide-react';

interface EndpointCardProps {
  endpoint: MonitorEndpoint;
  onSelect: (id: string) => void;
  onManualCheck: (id: string) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
}

export const EndpointCard: React.FC<EndpointCardProps> = ({
  endpoint,
  onSelect,
  onManualCheck,
  onDelete,
}) => {
  const [checking, setChecking] = useState(false);

  const handleCheck = async (e: React.MouseEvent) => {
    e.stopPropagation();
    setChecking(true);
    try {
      await onManualCheck(endpoint.id);
    } finally {
      setChecking(false);
    }
  };

  const handleDelete = async (e: React.MouseEvent) => {
    e.stopPropagation();
    if (confirm(`Are you sure you want to delete the monitor for "${endpoint.name}"?`)) {
      await onDelete(endpoint.id);
    }
  };

  const getStatusBadge = () => {
    switch (endpoint.current_status) {
      case 'UP':
        return (
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-950/90 text-emerald-400 border border-emerald-800 text-xs font-bold font-mono">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            <span>OPERATIONAL (UP)</span>
          </div>
        );
      case 'DEGRADED':
        return (
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-950/90 text-amber-400 border border-amber-800 text-xs font-bold font-mono">
            <AlertTriangle className="w-3.5 h-3.5" />
            <span>HIGH LATENCY</span>
          </div>
        );
      case 'DOWN':
        return (
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-rose-950/90 text-rose-400 border border-rose-800 text-xs font-bold font-mono animate-pulse">
            <XCircle className="w-3.5 h-3.5" />
            <span>OUTAGE (DOWN)</span>
          </div>
        );
      default:
        return (
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-800 text-slate-400 border border-slate-700 text-xs font-mono">
            <span>PENDING CHECK</span>
          </div>
        );
    }
  };

  const getMethodColor = (m: string) => {
    switch (m.toUpperCase()) {
      case 'GET': return 'bg-sky-950 text-sky-400 border-sky-800';
      case 'POST': return 'bg-emerald-950 text-emerald-400 border-emerald-800';
      case 'PUT': return 'bg-amber-950 text-amber-400 border-amber-800';
      case 'DELETE': return 'bg-rose-950 text-rose-400 border-rose-800';
      default: return 'bg-slate-800 text-slate-300 border-slate-700';
    }
  };

  return (
    <div
      onClick={() => onSelect(endpoint.id)}
      className="bg-[#0f172a] hover:bg-slate-900/90 border border-slate-800 hover:border-slate-700 rounded-2xl p-4 sm:p-5 transition cursor-pointer group shadow-lg flex flex-col justify-between select-none"
    >
      <div>
        {/* Top Header */}
        <div className="flex items-start justify-between gap-3 mb-3">
          <div className="flex items-center gap-2 flex-wrap">
            <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold border ${getMethodColor(endpoint.http_method)}`}>
              {endpoint.http_method}
            </span>
            <h3 className="text-sm font-bold text-white group-hover:text-emerald-400 transition truncate max-w-[220px] sm:max-w-xs">
              {endpoint.name}
            </h3>
          </div>
          {getStatusBadge()}
        </div>

        {/* Target URL */}
        <div className="flex items-center gap-1.5 text-xs text-slate-400 font-mono mb-4 bg-slate-950/60 px-3 py-1.5 rounded-xl border border-slate-800/80 overflow-hidden">
          <Globe className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
          <span className="truncate flex-1">{endpoint.url}</span>
        </div>

        {/* Real-time Metrics Grid */}
        <div className="grid grid-cols-3 gap-2 p-3 rounded-xl bg-slate-950/40 border border-slate-800/60 mb-4">
          <div className="text-center">
            <span className="text-[10px] font-mono text-slate-400 block uppercase">24h Uptime</span>
            <span className={`text-sm font-extrabold font-mono ${endpoint.uptime_percentage_24h >= 99 ? 'text-emerald-400' : 'text-amber-400'}`}>
              {endpoint.uptime_percentage_24h.toFixed(1)}%
            </span>
          </div>

          <div className="text-center border-x border-slate-800/80">
            <span className="text-[10px] font-mono text-slate-400 block uppercase">Latency</span>
            <span className="text-sm font-extrabold font-mono text-cyan-400">
              {endpoint.last_latency_ms !== null && endpoint.last_latency_ms !== undefined ? `${endpoint.last_latency_ms.toFixed(0)} ms` : '--'}
            </span>
          </div>

          <div className="text-center">
            <span className="text-[10px] font-mono text-slate-400 block uppercase">Status Code</span>
            <span className={`text-sm font-extrabold font-mono ${endpoint.last_status_code === endpoint.expected_status_code ? 'text-emerald-400' : 'text-rose-400'}`}>
              {endpoint.last_status_code || '--'}
            </span>
          </div>
        </div>

        {/* Visual 24h Uptime Progress Bar */}
        <div className="space-y-1 mb-2">
          <div className="flex justify-between text-[10px] font-mono text-slate-400">
            <span>Interval: {endpoint.check_interval_seconds}s</span>
            <span>
              {endpoint.last_checked_at
                ? `Checked: ${new Date(endpoint.last_checked_at).toLocaleTimeString()}`
                : 'Awaiting check'}
            </span>
          </div>
          <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
            <div
              className={`h-full rounded-full ${
                endpoint.current_status === 'DOWN'
                  ? 'bg-rose-500'
                  : endpoint.uptime_percentage_24h >= 99
                  ? 'bg-emerald-500'
                  : 'bg-amber-500'
              }`}
              style={{ width: `${Math.max(5, endpoint.uptime_percentage_24h)}%` }}
            />
          </div>
        </div>
      </div>

      {/* Action Footer */}
      <div className="pt-3 border-t border-slate-800/80 flex items-center justify-between gap-2 mt-2">
        <div className="flex items-center gap-1.5 text-xs text-slate-400 group-hover:text-slate-200 transition font-semibold">
          <span>View Timeseries History</span>
          <ChevronRight className="w-4 h-4" />
        </div>

        <div className="flex items-center gap-1.5">
          <button
            onClick={handleCheck}
            disabled={checking}
            title="Instant HTTP Ping"
            className="p-1.5 rounded-lg bg-slate-800 hover:bg-emerald-950 text-slate-300 hover:text-emerald-400 border border-slate-700 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${checking ? 'animate-spin text-emerald-400' : ''}`} />
          </button>

          <button
            onClick={handleDelete}
            title="Delete Monitor"
            className="p-1.5 rounded-lg bg-slate-800 hover:bg-rose-950 text-slate-400 hover:text-rose-400 border border-slate-700 transition"
          >
            <Trash2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
};
