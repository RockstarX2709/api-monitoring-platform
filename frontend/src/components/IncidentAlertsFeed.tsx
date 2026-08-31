import React from 'react';
import { IncidentAlert } from '../types';
import { AlertTriangle, CheckCircle2, ShieldAlert, Clock, ArrowRight } from 'lucide-react';

interface IncidentAlertsFeedProps {
  alerts: IncidentAlert[];
}

export const IncidentAlertsFeed: React.FC<IncidentAlertsFeedProps> = ({ alerts }) => {
  if (alerts.length === 0) {
    return (
      <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-6 text-center select-none shadow-lg">
        <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto mb-2 opacity-80" />
        <h3 className="text-sm font-bold text-white">All Systems Operational</h3>
        <p className="text-xs text-slate-400 font-mono mt-1">
          Zero active outages or latency degradation incidents detected.
        </p>
      </div>
    );
  }

  return (
    <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5 shadow-lg select-none">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-bold text-white flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-rose-400" />
          <span>Incident & Outage Feed</span>
        </h3>
        <span className="text-xs font-mono text-slate-400">{alerts.length} Total Events</span>
      </div>

      <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
        {alerts.map((a) => {
          const isResolved = a.resolved;
          const startedStr = new Date(a.started_at).toLocaleTimeString();
          const resolvedStr = a.resolved_at ? new Date(a.resolved_at).toLocaleTimeString() : 'Ongoing';

          return (
            <div
              key={a.id}
              className={`p-3.5 rounded-xl border transition ${
                isResolved
                  ? 'bg-slate-900/80 border-slate-800 text-slate-300'
                  : 'bg-rose-950/40 border-rose-800 text-rose-200 shadow-lg shadow-rose-950/30'
              }`}
            >
              <div className="flex items-start justify-between gap-2 mb-1.5">
                <div className="flex items-center gap-2">
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold uppercase ${
                      a.alert_type === 'DOWN'
                        ? 'bg-rose-950 text-rose-400 border border-rose-800'
                        : a.alert_type === 'RECOVERED'
                        ? 'bg-emerald-950 text-emerald-400 border border-emerald-800'
                        : 'bg-amber-950 text-amber-400 border border-amber-800'
                    }`}
                  >
                    {a.alert_type}
                  </span>
                  <span className="text-xs font-bold text-white truncate max-w-[200px]">
                    {a.endpoint_name || 'Target API'}
                  </span>
                </div>

                <span
                  className={`text-[10px] font-mono px-2 py-0.5 rounded-full ${
                    isResolved ? 'bg-slate-800 text-slate-400' : 'bg-rose-900 text-rose-300 animate-pulse font-bold'
                  }`}
                >
                  {isResolved ? 'RESOLVED' : 'ACTIVE OUTAGE'}
                </span>
              </div>

              <p className="text-xs font-sans text-slate-300 leading-relaxed mb-2">{a.message}</p>

              <div className="flex items-center gap-3 text-[10px] font-mono text-slate-400">
                <span className="flex items-center gap-1">
                  <Clock className="w-3 h-3" /> Started: {startedStr}
                </span>
                {isResolved && <span>• Resolved: {resolvedStr}</span>}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
