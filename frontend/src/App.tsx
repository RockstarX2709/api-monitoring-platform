import React, { useState, useEffect } from 'react';
import { useAuth } from './context/AuthContext';
import { Navbar } from './components/Navbar';
import { DashboardStats } from './components/DashboardStats';
import { EndpointCard } from './components/EndpointCard';
import { EndpointDetailModal } from './components/EndpointDetailModal';
import { IncidentAlertsFeed } from './components/IncidentAlertsFeed';
import { AddEndpointModal } from './components/AddEndpointModal';
import { AuthModal } from './components/AuthModal';
import { api } from './services/api';
import { DashboardSummary, IncidentAlert, MonitorEndpoint } from './types';
import { Activity, Search, Filter, Plus, ShieldCheck, Sparkles } from 'lucide-react';

export const App: React.FC = () => {
  const { user } = useAuth();
  const [endpoints, setEndpoints] = useState<MonitorEndpoint[]>([]);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [alerts, setAlerts] = useState<IncidentAlert[]>([]);
  const [selectedEndpointId, setSelectedEndpointId] = useState<string | null>(null);

  // Modals
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [isAuthOpen, setIsAuthOpen] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);

  // Filters & Search
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'UP' | 'DOWN' | 'DEGRADED'>('ALL');

  const loadData = async () => {
    try {
      const [endpointsData, summaryData, alertsData] = await Promise.all([
        api.listEndpoints(),
        api.getDashboardSummary(),
        api.listAlerts(),
      ]);
      setEndpoints(endpointsData);
      setSummary(summaryData);
      setAlerts(alertsData);
    } catch (e) {
      console.error('Failed to load dashboard data:', e);
    }
  };

  useEffect(() => {
    loadData();
    // Auto-refresh every 10 seconds to show live polling updates
    const timer = setInterval(loadData, 10000);
    return () => clearInterval(timer);
  }, [user]);

  const handleRefresh = async () => {
    setIsRefreshing(true);
    await loadData();
    setTimeout(() => setIsRefreshing(false), 500);
  };

  const handleCreateEndpoint = async (data: any) => {
    await api.createEndpoint(data);
    await loadData();
  };

  const handleManualCheck = async (id: string) => {
    await api.triggerManualCheck(id);
    await loadData();
  };

  const handleDeleteEndpoint = async (id: string) => {
    await api.deleteEndpoint(id);
    await loadData();
  };

  const filteredEndpoints = endpoints.filter((e) => {
    const matchesSearch =
      e.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      e.url.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesStatus = statusFilter === 'ALL' || e.current_status === statusFilter;
    return matchesSearch && matchesStatus;
  });

  return (
    <div className="min-h-screen bg-[#0b0f19] text-slate-100 flex flex-col font-sans">
      <Navbar
        onOpenAddModal={() => setIsAddOpen(true)}
        onOpenAuth={() => setIsAuthOpen(true)}
        onRefresh={handleRefresh}
        isRefreshing={isRefreshing}
      />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6">
        {/* KPI Summary Widgets */}
        <DashboardStats summary={summary} />

        {/* Filter and Search Bar */}
        <div className="flex flex-col sm:flex-row gap-3 items-center justify-between bg-[#0f172a] border border-slate-800 p-3 sm:p-4 rounded-2xl shadow-lg">
          <div className="relative w-full sm:w-80">
            <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Filter services by name or URL..."
              className="w-full bg-slate-900 border border-slate-800 rounded-xl pl-9 pr-3 py-2 text-xs text-white focus:outline-none focus:border-emerald-500 font-sans"
            />
          </div>

          <div className="flex items-center gap-1 bg-slate-900 p-1 rounded-xl border border-slate-800 text-xs w-full sm:w-auto overflow-x-auto">
            {(['ALL', 'UP', 'DEGRADED', 'DOWN'] as const).map((st) => (
              <button
                key={st}
                onClick={() => setStatusFilter(st)}
                className={`flex-1 sm:flex-initial px-3 py-1.5 rounded-lg font-mono font-bold transition text-xs ${
                  statusFilter === st
                    ? st === 'UP'
                      ? 'bg-emerald-600 text-slate-950 shadow'
                      : st === 'DOWN'
                      ? 'bg-rose-600 text-white shadow'
                      : st === 'DEGRADED'
                      ? 'bg-amber-600 text-slate-950 shadow'
                      : 'bg-indigo-600 text-white shadow'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {st}
              </button>
            ))}
          </div>
        </div>

        {/* Monitored Services Grid */}
        <div>
          <div className="flex items-center justify-between mb-3 px-1">
            <h2 className="text-sm font-bold text-slate-200 uppercase font-mono flex items-center gap-1.5">
              <Activity className="w-4 h-4 text-emerald-400" />
              <span>Target Endpoints ({filteredEndpoints.length})</span>
            </h2>
            <span className="text-xs text-slate-400 font-mono">
              Auto-refreshing every 10s
            </span>
          </div>

          {filteredEndpoints.length === 0 ? (
            <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-12 text-center shadow-lg">
              <Activity className="w-10 h-10 text-slate-400 mx-auto mb-3 opacity-40" />
              <h3 className="text-base font-bold text-white mb-1">No Monitored Endpoints Found</h3>
              <p className="text-xs text-slate-400 font-mono mb-4">
                Register your first HTTP service to track uptime and response latency.
              </p>
              <button
                onClick={() => setIsAddOpen(true)}
                className="inline-flex items-center gap-2 px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-bold rounded-xl text-xs transition"
              >
                <Plus className="w-4 h-4" />
                <span>Add Target Endpoint</span>
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {filteredEndpoints.map((ep) => (
                <EndpointCard
                  key={ep.id}
                  endpoint={ep}
                  onSelect={(id) => setSelectedEndpointId(id)}
                  onManualCheck={handleManualCheck}
                  onDelete={handleDeleteEndpoint}
                />
              ))}
            </div>
          )}
        </div>

        {/* Incident Alerts Feed */}
        <IncidentAlertsFeed alerts={alerts} />
      </main>

      {/* Modals */}
      <AddEndpointModal
        isOpen={isAddOpen}
        onClose={() => setIsAddOpen(false)}
        onSubmit={handleCreateEndpoint}
      />
      <EndpointDetailModal
        endpointId={selectedEndpointId}
        isOpen={!!selectedEndpointId}
        onClose={() => setSelectedEndpointId(null)}
        onRefreshList={loadData}
      />
      <AuthModal isOpen={isAuthOpen} onClose={() => setIsAuthOpen(false)} />
    </div>
  );
};
