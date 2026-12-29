import React from 'react';
import { CircuitState, EndpointStatus, IncidentSeverity, IncidentStatus } from '../types';

export const EndpointStatusBadge: React.FC<{ status: EndpointStatus }> = ({ status }) => {
  const styles: Record<EndpointStatus, string> = {
    UP: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
    DEGRADED: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
    DOWN: 'bg-rose-500/10 text-rose-400 border-rose-500/30',
    PENDING: 'bg-slate-800 text-slate-400 border-slate-700',
  };
  const dotStyles: Record<EndpointStatus, string> = {
    UP: 'bg-emerald-400',
    DEGRADED: 'bg-amber-400',
    DOWN: 'bg-rose-400 animate-pulse',
    PENDING: 'bg-slate-500',
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-mono font-semibold border ${styles[status]}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${dotStyles[status]}`} />
      {status}
    </span>
  );
};

export const CircuitBadge: React.FC<{ state: CircuitState }> = ({ state }) => {
  const styles: Record<CircuitState, string> = {
    CLOSED: 'bg-slate-800/80 text-slate-300 border-slate-700',
    OPEN: 'bg-rose-950/70 text-rose-300 border-rose-800',
    HALF_OPEN: 'bg-amber-950/70 text-amber-300 border-amber-800',
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-mono font-medium border ${styles[state]}`}
    >
      CB: {state}
    </span>
  );
};

export const IncidentStatusBadge: React.FC<{ status: IncidentStatus }> = ({ status }) => {
  const styles: Record<IncidentStatus, string> = {
    OPEN: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
    ACKNOWLEDGED: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    RESOLVED: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-mono font-semibold border ${styles[status]}`}
    >
      {status}
    </span>
  );
};

export const SeverityBadge: React.FC<{ severity: IncidentSeverity }> = ({ severity }) => {
  const cls =
    severity === 'CRITICAL'
      ? 'bg-rose-950/80 text-rose-300 border-rose-800'
      : 'bg-amber-950/80 text-amber-300 border-amber-800';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-mono font-bold border ${cls}`}>
      {severity}
    </span>
  );
};

export const MethodBadge: React.FC<{ method: string }> = ({ method }) => {
  const m = method.toUpperCase();
  const map: Record<string, string> = {
    GET: 'bg-sky-500/10 text-sky-300 border-sky-500/30',
    POST: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30',
    PUT: 'bg-amber-500/10 text-amber-300 border-amber-500/30',
    PATCH: 'bg-purple-500/10 text-purple-300 border-purple-500/30',
    DELETE: 'bg-rose-500/10 text-rose-300 border-rose-500/30',
    HEAD: 'bg-slate-800 text-slate-300 border-slate-700',
  };
  return (
    <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold border ${map[m] || map.HEAD}`}>
      {m}
    </span>
  );
};
