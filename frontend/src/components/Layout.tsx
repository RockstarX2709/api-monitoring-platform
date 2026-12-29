import React, { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bell,
  Globe,
  LayoutDashboard,
  LogOut,
  Menu,
  Plus,
  Settings,
  ShieldAlert,
  Wifi,
  WifiOff,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { WsConnectionState } from '../hooks/useWebSocket';
import { WorkerHealth } from '../types';

interface LayoutProps {
  wsState: WsConnectionState;
  workerHealth: WorkerHealth | null;
  openIncidentsCount: number;
}

export const Layout: React.FC<LayoutProps> = ({
  wsState,
  workerHealth,
  openIncidentsCount,
}) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = [
    { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
    { to: '/endpoints', label: 'Monitored APIs', icon: Globe },
    { to: '/endpoints/new', label: 'Add API', icon: Plus },
    {
      to: '/incidents',
      label: 'Incidents',
      icon: ShieldAlert,
      badge: openIncidentsCount > 0 ? openIncidentsCount : undefined,
    },
    { to: '/analytics', label: 'Analytics', icon: BarChart3 },
    { to: '/settings/notifications', label: 'Notifications', icon: Bell },
    { to: '/settings/account', label: 'Account', icon: Settings },
  ];

  const renderNav = () => (
    <nav className="flex-1 px-3 py-4 space-y-1">
      {navItems.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center justify-between px-3 py-2.5 rounded-xl text-xs font-semibold transition ${
                isActive
                  ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                  : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/60 border border-transparent'
              }`
            }
          >
            <span className="flex items-center gap-2.5">
              <Icon className="w-4 h-4" />
              <span>{item.label}</span>
            </span>
            {item.badge !== undefined && (
              <span className="px-1.5 py-0.5 rounded-full text-[10px] font-mono bg-rose-500/20 text-rose-300 border border-rose-500/40">
                {item.badge}
              </span>
            )}
          </NavLink>
        );
      })}
    </nav>
  );

  return (
    <div className="min-h-screen bg-[#0b0f19] text-slate-100 flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:flex-col lg:w-64 bg-[#0f172a] border-r border-slate-800 sticky top-0 h-screen">
        <div className="px-5 py-4 border-b border-slate-800 flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-emerald-500 to-cyan-500 flex items-center justify-center shadow-lg shadow-emerald-500/20">
            <Activity className="w-5 h-5 text-slate-950 stroke-[2.5]" />
          </div>
          <div>
            <span className="font-extrabold text-sm tracking-wide text-white block">API PULSE</span>
            <span className="text-[10px] font-mono text-slate-400">Observability v2.0</span>
          </div>
        </div>

        {renderNav()}

        {/* Worker Health Summary in Sidebar Footer */}
        <div className="p-4 border-t border-slate-800 space-y-2.5 text-[11px] font-mono">
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Worker Engine</span>
            <span
              className={`flex items-center gap-1.5 ${
                workerHealth?.is_running ? 'text-emerald-400' : 'text-amber-400'
              }`}
            >
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  workerHealth?.is_running ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'
                }`}
              />
              {workerHealth?.is_running ? 'ACTIVE' : 'PAUSED'}
            </span>
          </div>
          <div className="flex items-center justify-between text-slate-400">
            <span>Throughput</span>
            <span className="text-slate-200">{workerHealth?.checks_per_minute ?? 0}/min</span>
          </div>
          <div className="flex items-center justify-between text-slate-400">
            <span>Memory</span>
            <span className="text-slate-200">{workerHealth?.memory_mb ?? 0} MB</span>
          </div>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/70" onClick={() => setMobileOpen(false)} />
          <div className="relative w-64 bg-[#0f172a] border-r border-slate-800 flex flex-col h-full z-10">
            <div className="px-4 py-4 border-b border-slate-800 flex items-center justify-between">
              <span className="font-extrabold text-sm text-white">API PULSE</span>
              <button
                onClick={() => setMobileOpen(false)}
                className="p-1 text-slate-400 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            {renderNav()}
          </div>
        </div>
      )}

      {/* Main Content Shell */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-[#0f172a]/90 backdrop-blur-md border-b border-slate-800 px-4 sm:px-6 py-3 flex items-center justify-between gap-4 sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
              className="lg:hidden p-2 rounded-xl bg-slate-800 text-slate-300"
            >
              <Menu className="w-4 h-4" />
            </button>

            <div
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-mono border ${
                wsState === 'connected'
                  ? 'bg-emerald-950/70 text-emerald-300 border-emerald-800/70'
                  : wsState === 'connecting'
                  ? 'bg-amber-950/70 text-amber-300 border-amber-800/70'
                  : 'bg-slate-800 text-slate-400 border-slate-700'
              }`}
            >
              {wsState === 'connected' ? (
                <Wifi className="w-3 h-3" />
              ) : (
                <WifiOff className="w-3 h-3" />
              )}
              <span>
                {wsState === 'connected'
                  ? 'LIVE STREAM'
                  : wsState === 'connecting'
                  ? 'RECONNECTING'
                  : 'OFFLINE'}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => navigate('/endpoints/new')}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-bold rounded-xl text-xs transition"
            >
              <Plus className="w-3.5 h-3.5 stroke-[2.5]" />
              <span className="hidden sm:inline">Add API</span>
            </button>

            {user && (
              <div className="flex items-center gap-2.5 pl-3 border-l border-slate-800">
                <div className="hidden sm:block text-right">
                  <div className="text-xs font-semibold text-slate-200 leading-tight">
                    {user.full_name || user.email}
                  </div>
                  <div className="text-[10px] font-mono text-slate-400">{user.email}</div>
                </div>
                <button
                  onClick={logout}
                  title="Sign Out"
                  className="p-2 rounded-xl bg-slate-800 hover:bg-rose-950 text-slate-400 hover:text-rose-400 border border-slate-700 transition"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
