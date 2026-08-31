import React from 'react';
import { DashboardSummary } from '../types';
import { Activity, CheckCircle2, AlertTriangle, XCircle, Clock, Zap, Database } from 'lucide-react';

interface DashboardStatsProps {
  summary: DashboardSummary | null;
}

export const DashboardStats: React.FC<DashboardStatsProps> = ({ summary }) => {
  if (!summary) return null;

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6 select-none">
      {/* 1. Global Uptime */}
      <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4 shadow-lg flex items-center justify-between">
        <div>
          <span className="text-[11px] font-mono font-bold text-slate-400 uppercase tracking-wider block mb-1">
            Global 24h Uptime
          </span>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl sm:text-3xl font-extrabold text-white">
              {summary.global_uptime_24h.toFixed(1)}%
            </span>
            <span className={`text-xs font-bold font-mono ${summary.global_uptime_24h >= 99 ? 'text-emerald-400' : 'text-amber-400'}`}>
              {summary.global_uptime_24h >= 99 ? 'Nominal' : 'Degraded'}
            </span>
          </div>
        </div>
        <div className="w-11 h-11 rounded-xl bg-emerald-950/80 border border-emerald-800/80 text-emerald-400 flex items-center justify-center shadow-md">
          <CheckCircle2 className="w-6 h-6" />
        </div>
      </div>

      {/* 2. Average Latency */}
      <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4 shadow-lg flex items-center justify-between">
        <div>
          <span className="text-[11px] font-mono font-bold text-slate-400 uppercase tracking-wider block mb-1">
            Average Response Time
          </span>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl sm:text-3xl font-extrabold text-white">
              {summary.average_latency_ms.toFixed(0)} <span className="text-sm font-mono font-normal text-slate-400">ms</span>
            </span>
          </div>
        </div>
        <div className="w-11 h-11 rounded-xl bg-cyan-950/80 border border-cyan-800/80 text-cyan-400 flex items-center justify-center shadow-md">
          <Clock className="w-6 h-6" />
        </div>
      </div>

      {/* 3. Monitored Endpoints Health Breakdown */}
      <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4 shadow-lg flex items-center justify-between">
        <div>
          <span className="text-[11px] font-mono font-bold text-slate-400 uppercase tracking-wider block mb-1">
            Monitored Services
          </span>
          <div className="flex items-center gap-2 mt-0.5">
            <span className="text-xl font-extrabold text-white">{summary.total_endpoints} Total</span>
            <div className="flex items-center gap-1.5 text-[11px] font-mono font-bold">
              <span className="text-emerald-400 bg-emerald-950 px-1.5 py-0.5 rounded border border-emerald-800/60">
                {summary.healthy_endpoints} UP
              </span>
              {summary.down_endpoints > 0 && (
                <span className="text-rose-400 bg-rose-950 px-1.5 py-0.5 rounded border border-rose-800/60">
                  {summary.down_endpoints} DOWN
                </span>
              )}
            </div>
          </div>
        </div>
        <div className="w-11 h-11 rounded-xl bg-indigo-950/80 border border-indigo-800/80 text-indigo-400 flex items-center justify-center shadow-md">
          <Zap className="w-6 h-6" />
        </div>
      </div>

      {/* 4. Active Outages / Checks */}
      <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4 shadow-lg flex items-center justify-between">
        <div>
          <span className="text-[11px] font-mono font-bold text-slate-400 uppercase tracking-wider block mb-1">
            Active Incidents
          </span>
          <div className="flex items-baseline gap-2">
            <span className={`text-2xl sm:text-3xl font-extrabold ${summary.active_incidents_count > 0 ? 'text-rose-400' : 'text-slate-200'}`}>
              {summary.active_incidents_count}
            </span>
            <span className="text-[11px] font-mono text-slate-400">
              ({summary.total_checks_recorded} health logs)
            </span>
          </div>
        </div>
        <div className={`w-11 h-11 rounded-xl border flex items-center justify-center shadow-md ${
          summary.active_incidents_count > 0
            ? 'bg-rose-950/80 border-rose-800 text-rose-400 animate-pulse'
            : 'bg-slate-900 border-slate-800 text-slate-400'
        }`}>
          {summary.active_incidents_count > 0 ? <AlertTriangle className="w-6 h-6" /> : <CheckCircle2 className="w-6 h-6 text-emerald-400" />}
        </div>
      </div>
    </div>
  );
};
