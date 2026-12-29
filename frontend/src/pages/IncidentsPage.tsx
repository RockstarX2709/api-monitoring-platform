import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, Clock, ShieldAlert, X } from 'lucide-react';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import { Incident, IncidentStatus } from '../types';
import { TableSkeleton } from '../components/Skeleton';
import { IncidentStatusBadge, SeverityBadge } from '../components/StatusBadge';

export const IncidentsPage: React.FC<{
  refreshTick: number;
  onChanged: () => Promise<void>;
}> = ({ refreshTick, onChanged }) => {
  const navigate = useNavigate();
  const { addToast } = useToast();

  const [statusFilter, setStatusFilter] = useState<'ALL' | IncidentStatus>('ALL');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [loading, setLoading] = useState(true);

  const [actionModal, setActionModal] = useState<{
    incident: Incident;
    mode: 'ack' | 'resolve';
  } | null>(null);
  const [note, setNote] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.listIncidents({
        status: statusFilter === 'ALL' ? undefined : statusFilter,
        page,
        page_size: 20,
      });
      setIncidents(res.items);
      setTotalPages(res.total_pages);
    } catch (err: any) {
      addToast('error', 'Failed to load incidents', err.message);
    } finally {
      setLoading(false);
    }
  }, [statusFilter, page, addToast]);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  const handleAction = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!actionModal) return;
    setSubmitting(true);
    try {
      if (actionModal.mode === 'ack') {
        await api.acknowledgeIncident(actionModal.incident.id, note);
        addToast('info', 'Incident acknowledged', actionModal.incident.title);
      } else {
        await api.resolveIncident(actionModal.incident.id, note);
        addToast('success', 'Incident resolved', actionModal.incident.title);
      }
      setActionModal(null);
      setNote('');
      await Promise.all([load(), onChanged()]);
    } catch (err: any) {
      addToast('error', 'Action failed', err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white">Incident Management</h1>
          <p className="text-xs text-slate-400">
            Track outages, acknowledge active alerts, and audit automated recovery timelines
          </p>
        </div>

        <div className="flex items-center gap-1 bg-[#0f172a] border border-slate-800 p-1 rounded-xl">
          {(['ALL', 'OPEN', 'ACKNOWLEDGED', 'RESOLVED'] as const).map((st) => (
            <button
              key={st}
              onClick={() => {
                setStatusFilter(st);
                setPage(1);
              }}
              className={`px-3 py-1.5 rounded-lg text-[11px] font-mono font-bold transition ${
                statusFilter === st ? 'bg-emerald-600 text-slate-950' : 'text-slate-400 hover:text-white'
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      {loading && incidents.length === 0 ? (
        <TableSkeleton rows={5} />
      ) : incidents.length === 0 ? (
        <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-12 text-center">
          <CheckCircle2 className="w-10 h-10 text-emerald-400 mx-auto mb-3" />
          <h3 className="text-base font-bold text-white">No incidents found</h3>
          <p className="text-xs text-slate-400 mt-1">
            No {statusFilter === 'ALL' ? '' : statusFilter.toLowerCase()} incidents match your view.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {incidents.map((inc) => (
            <div
              key={inc.id}
              className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
            >
              <div className="space-y-2 min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <IncidentStatusBadge status={inc.status} />
                  <SeverityBadge severity={inc.severity} />
                  <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 font-mono text-[10px]">
                    {inc.failure_category}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-slate-900 text-slate-400 font-mono text-[10px]">
                    {inc.failure_count} failure{inc.failure_count === 1 ? '' : 's'}
                  </span>
                </div>

                <div>
                  <button
                    onClick={() => navigate(`/endpoints/${inc.endpoint_id}`)}
                    className="text-sm font-bold text-white hover:text-emerald-400 transition text-left"
                  >
                    {inc.endpoint_name || inc.title}
                  </button>
                  <p className="text-xs text-slate-300 mt-0.5">{inc.message}</p>
                  {inc.acknowledgement_note && (
                    <p className="text-[11px] font-mono text-amber-300/90 mt-1">
                      Note: {inc.acknowledgement_note}
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-4 text-[11px] font-mono text-slate-400">
                  <span className="flex items-center gap-1">
                    <Clock className="w-3.5 h-3.5" /> Started: {new Date(inc.started_at).toLocaleString()}
                  </span>
                  {inc.acknowledged_at && (
                    <span>Ack: {new Date(inc.acknowledged_at).toLocaleString()}</span>
                  )}
                  {inc.resolved_at && (
                    <span className="text-emerald-400">
                      Resolved: {new Date(inc.resolved_at).toLocaleString()} ({inc.duration_seconds?.toFixed(1)}s)
                    </span>
                  )}
                </div>
              </div>

              {inc.status !== 'RESOLVED' && (
                <div className="flex items-center gap-2 shrink-0">
                  {inc.status === 'OPEN' && (
                    <button
                      onClick={() => setActionModal({ incident: inc, mode: 'ack' })}
                      className="px-3.5 py-2 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 text-amber-300 border border-amber-500/40 text-xs font-bold transition"
                    >
                      Acknowledge
                    </button>
                  )}
                  <button
                    onClick={() => setActionModal({ incident: inc, mode: 'resolve' })}
                    className="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-slate-950 text-xs font-bold transition"
                  >
                    Resolve
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {totalPages > 1 && (
        <div className="flex items-center justify-end gap-2 text-xs font-mono">
          <button
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="px-3 py-1.5 rounded-xl bg-slate-800 disabled:opacity-40 text-slate-200"
          >
            Previous
          </button>
          <span className="text-slate-400">
            Page {page} / {totalPages}
          </span>
          <button
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
            className="px-3 py-1.5 rounded-xl bg-slate-800 disabled:opacity-40 text-slate-200"
          >
            Next
          </button>
        </div>
      )}

      {/* Acknowledge / Resolve Modal */}
      {actionModal && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-[#0f172a] border border-slate-800 rounded-2xl max-w-md w-full p-6 relative">
            <button
              onClick={() => setActionModal(null)}
              className="absolute top-4 right-4 text-slate-400 hover:text-white"
            >
              <X className="w-4 h-4" />
            </button>
            <div className="flex items-center gap-2 mb-3">
              <ShieldAlert className="w-5 h-5 text-amber-400" />
              <h3 className="text-base font-bold text-white">
                {actionModal.mode === 'ack' ? 'Acknowledge Incident' : 'Resolve Incident'}
              </h3>
            </div>
            <p className="text-xs text-slate-400 mb-4">{actionModal.incident.title}</p>
            <form onSubmit={handleAction} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Resolution / Triage Note (optional)
                </label>
                <textarea
                  rows={3}
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Investigating upstream gateway timeout..."
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl p-3 text-xs text-white focus:outline-none focus:border-emerald-500"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setActionModal(null)}
                  className="px-4 py-2 rounded-xl bg-slate-800 text-slate-300 text-xs font-semibold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-bold text-xs"
                >
                  {submitting ? 'Updating...' : 'Confirm'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
