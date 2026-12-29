import React from 'react';

export const CardSkeleton: React.FC<{ className?: string }> = ({ className = '' }) => (
  <div className={`bg-[#0f172a] border border-slate-800 rounded-2xl p-5 animate-pulse ${className}`}>
    <div className="h-3 bg-slate-800 rounded w-1/3 mb-3" />
    <div className="h-7 bg-slate-800 rounded w-1/2 mb-2" />
    <div className="h-3 bg-slate-800/70 rounded w-2/3" />
  </div>
);

export const TableSkeleton: React.FC<{ rows?: number }> = ({ rows = 5 }) => (
  <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4 space-y-3 animate-pulse">
    {Array.from({ length: rows }).map((_, i) => (
      <div key={i} className="h-10 bg-slate-900 rounded-xl" />
    ))}
  </div>
);
