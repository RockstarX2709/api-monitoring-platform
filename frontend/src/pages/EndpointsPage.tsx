import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ChevronRight,
  Edit3,
  Globe,
  Pause,
  Play,
  Plus,
  RefreshCw,
  Search,
  Trash2,
} from 'lucide-react';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import { EndpointStatus, MonitorEndpoint } from '../types';
import { ConfirmModal } from '../components/ConfirmModal';
import { CardSkeleton } from '../components/Skeleton';
import { CircuitBadge, EndpointStatusBadge, MethodBadge } from '../components/StatusBadge';

interface EndpointsPageProps {
  endpoints: MonitorEndpoint[];
  loading: boolean;
  onRefresh: () => Promise<void>;
}

export const EndpointsPage: React.FC<EndpointsPageProps> = ({
  endpoints,
  loading,
  onRefresh,
}) => {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'ALL' | EndpointStatus>('ALL');
  const [checkingId, setCheckingId] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<MonitorEndpoint | null>(null);
  const [deleting, setDeleting] = useState(false);

  const filtered = endpoints.filter((ep) => {
    const q = search.toLowerCase();
    const matchesSearch =
      ep.name.toLowerCase().includes(q) || ep.url.toLowerCase().includes(q);
    const matchesStatus = statusFilter === 'ALL' || ep.current_status === statusFilter;
    return matchesSearch && matchesStatus;
  });

  const handleManualCheck = async (e: React.MouseEvent, ep: MonitorEndpoint) => {
    e.stopPropagation();
    setCheckingId(ep.id);
    try {
      const updated = await api.triggerManualCheck(ep.id);
      addToast(
        updated.current_status === 'UP' ? 'success' : 'warning',
        `${ep.name}: ${updated.current_status}`,
        updated.last_latency_ms
          ? `Latency ${updated.last_latency_ms.toFixed(0)} ms (HTTP ${updated.last_status_code || 'ERR'})`
          : updated.last_error_message || undefined
      );
      await onRefresh();
    } catch (err: any) {
      addToast('error', 'Check failed', err.message);
    } finally {
      setCheckingId(null);
    }
  };

  const handleToggleActive = async (e: React.MouseEvent, ep: MonitorEndpoint) => {
    e.stopPropagation();
    try {
      await api.updateEndpoint(ep.id, { is_active: !ep.is_active });
      addToast(
        'info',
        ep.is_active ? 'Monitor paused' : 'Monitor resumed',
        `${ep.name} is now ${ep.is_active ? 'paused' : 'active'}.`
      );
      await onRefresh();
    } catch (err: any) {
      addToast('error', 'Update failed', err.message);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.deleteEndpoint(deleteTarget.id);
      addToast('success', 'Monitor deleted', `${deleteTarget.name} has been removed.`);
      setDeleteTarget(null);
      await onRefresh();
    } catch (err: any) {
      addToast('error', 'Delete failed', err.message);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white">Monitored APIs</h1>
          <p className="text-xs text-slate-400">
            Configure intervals, trigger manual probes, and inspect endpoint reliability
          </p>
        </div>
        <button
          onClick={() => navigate('/endpoints/new')}
          className="flex items-center gap-1.5 px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-bold rounded-xl text-xs transition self-start"
        >
          <Plus className="w-4 h-4 stroke-[2.5]" />
          <span>Add Monitored API</span>
        </button>
      </div>

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-3 items-center justify-between bg-[#0f172a] border border-slate-800 p-3.5 rounded-2xl">
        <div className="relative w-full sm:w-80">
          <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by service name or URL..."
            className="w-full bg-slate-900 border border-slate-800 rounded-xl pl-9 pr-3 py-2 text-xs text-white focus:outline-none focus:border-emerald-500"
          />
        </div>

        <div className="flex items-center gap-1 bg-slate-900 p-1 rounded-xl border border-slate-800 w-full sm:w-auto overflow-x-auto">
          {(['ALL', 'UP', 'DEGRADED', 'DOWN', 'PENDING'] as const).map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1.5 rounded-lg font-mono text-[11px] font-bold transition ${
                statusFilter === st
                  ? 'bg-emerald-600 text-slate-950'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      {loading && endpoints.length === 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <CardSkeleton key={i} />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-12 text-center">
          <Globe className="w-10 h-10 text-slate-500 mx-auto mb-3" />
          <h3 className="text-base font-bold text-white">No endpoints match your filter</h3>
          <p className="text-xs text-slate-400 mt-1 mb-4">
            Register an API endpoint to begin automated availability and latency checks.
          </p>
          <button
            onClick={() => navigate('/endpoints/new')}
            className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-bold rounded-xl text-xs"
          >
            Add Target API
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered.map((ep) => (
            <div
              key={ep.id}
              onClick={() => navigate(`/endpoints/${ep.id}`)}
              className="bg-[#0f172a] hover:bg-slate-900/90 border border-slate-800 hover:border-slate-700 rounded-2xl p-5 cursor-pointer transition flex flex-col justify-between"
            >
              <div>
                <div className="flex items-start justify-between gap-2 mb-3">
                  <div className="flex items-center gap-2 min-w-0">
                    <MethodBadge method={ep.http_method} />
                    <h3 className="text-sm font-bold text-white truncate">{ep.name}</h3>
                  </div>
                  <EndpointStatusBadge status={ep.current_status} />
                </div>

                <div className="text-[11px] font-mono text-slate-400 bg-slate-950/60 border border-slate-800/80 rounded-xl px-3 py-1.5 truncate mb-4">
                  {ep.url}
                </div>

                <div className="grid grid-cols-3 gap-2 p-3 rounded-xl bg-slate-950/40 border border-slate-800/60 mb-3 text-center font-mono">
                  <div>
                    <span className="text-[10px] text-slate-500 block">UPTIME</span>
                    <span className="text-xs font-bold text-emerald-400">
                      {ep.uptime_percentage_24h.toFixed(1)}%
                    </span>
                  </div>
                  <div className="border-x border-slate-800">
                    <span className="text-[10px] text-slate-500 block">LATENCY</span>
                    <span className="text-xs font-bold text-cyan-400">
                      {ep.last_latency_ms != null ? `${ep.last_latency_ms.toFixed(0)}ms` : '--'}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] text-slate-500 block">CODE</span>
                    <span className="text-xs font-bold text-slate-200">
                      {ep.last_status_code || '--'}
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-between text-[10px] font-mono text-slate-400 mb-3">
                  <span>Every {ep.check_interval_seconds}s</span>
                  <div className="flex items-center gap-1.5">
                    {!ep.is_active && (
                      <span className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-400">PAUSED</span>
                    )}
                    <CircuitBadge state={ep.circuit_state} />
                  </div>
                </div>
              </div>

              <div className="pt-3 border-t border-slate-800 flex items-center justify-between">
                <span className="text-xs text-slate-400 flex items-center gap-1 font-semibold">
                  Details <ChevronRight className="w-3.5 h-3.5" />
                </span>

                <div className="flex items-center gap-1.5">
                  <button
                    onClick={(e) => handleManualCheck(e, ep)}
                    disabled={checkingId === ep.id}
                    title="Run check now"
                    className="p-1.5 rounded-lg bg-slate-800 hover:bg-emerald-950 text-slate-300 hover:text-emerald-400 border border-slate-700 transition"
                  >
                    <RefreshCw
                      className={`w-3.5 h-3.5 ${checkingId === ep.id ? 'animate-spin text-emerald-400' : ''}`}
                    />
                  </button>
                  <button
                    onClick={(e) => handleToggleActive(e, ep)}
                    title={ep.is_active ? 'Pause monitor' : 'Resume monitor'}
                    className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 transition"
                  >
                    {ep.is_active ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      navigate(`/endpoints/${ep.id}/edit`);
                    }}
                    title="Edit monitor"
                    className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 transition"
                  >
                    <Edit3 className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      setDeleteTarget(ep);
                    }}
                    title="Delete monitor"
                    className="p-1.5 rounded-lg bg-slate-800 hover:bg-rose-950 text-slate-400 hover:text-rose-400 border border-slate-700 transition"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <ConfirmModal
        isOpen={!!deleteTarget}
        title="Delete Monitored API"
        description={`Remove "${deleteTarget?.name}" and its historical check logs and incidents? This action cannot be undone.`}
        confirmLabel="Delete Monitor"
        isLoading={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={confirmDelete}
      />
    </div>
  );
};
