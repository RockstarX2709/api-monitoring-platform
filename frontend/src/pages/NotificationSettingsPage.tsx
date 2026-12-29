import React, { useCallback, useEffect, useState } from 'react';
import { Bell, Mail, Save, Send, Webhook } from 'lucide-react';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import { NotificationChannel, NotificationLog, UserPreference } from '../types';
import { CardSkeleton } from '../components/Skeleton';

export const NotificationSettingsPage: React.FC = () => {
  const { addToast } = useToast();
  const [pref, setPref] = useState<UserPreference | null>(null);
  const [logs, setLogs] = useState<NotificationLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      const [prefData, logPage] = await Promise.all([
        api.getPreferences(),
        api.listNotificationLogs(1, 20),
      ]);
      setPref(prefData);
      setLogs(logPage.items);
    } catch (err: any) {
      addToast('error', 'Failed to load notification settings', err.message);
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => {
    load();
  }, [load]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pref) return;
    setSaving(true);
    try {
      const updated = await api.updatePreferences({
        ...pref,
        webhook_url: pref.webhook_url?.trim() || null,
        alert_email: pref.alert_email?.trim() || null,
      });
      setPref(updated);
      addToast('success', 'Notification settings saved');
    } catch (err: any) {
      addToast('error', 'Failed to save preferences', err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async (channel: NotificationChannel) => {
    try {
      const log = await api.sendTestNotification(channel);
      addToast(
        log.status === 'SENT' ? 'success' : 'warning',
        `Test ${channel}: ${log.status}`,
        log.error_detail || `Delivered to ${log.recipient}`
      );
      await load();
    } catch (err: any) {
      addToast('error', 'Test failed', err.message);
    }
  };

  if (loading || !pref) {
    return <CardSkeleton className="h-96" />;
  }

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-xl font-bold text-white">Notification Settings</h1>
        <p className="text-xs text-slate-400">
          Configure Email/SMTP and Webhook alerting channels, cooldown policies, and event subscriptions
        </p>
      </div>

      <form
        onSubmit={handleSave}
        className="bg-[#0f172a] border border-slate-800 rounded-2xl p-6 space-y-6"
      >
        {/* Channels */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold text-white">
                <Mail className="w-4 h-4 text-emerald-400" />
                <span>Email Alerts (SMTP)</span>
              </div>
              <input
                type="checkbox"
                checked={pref.email_notifications_enabled}
                onChange={(e) =>
                  setPref({ ...pref, email_notifications_enabled: e.target.checked })
                }
                className="accent-emerald-500 w-4 h-4"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Alert Email Address</label>
              <input
                type="email"
                value={pref.alert_email || ''}
                onChange={(e) => setPref({ ...pref, alert_email: e.target.value })}
                placeholder="oncall@company.com"
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white"
              />
            </div>
            <button
              type="button"
              onClick={() => handleTest('EMAIL')}
              className="flex items-center gap-1.5 text-xs text-emerald-400 hover:text-emerald-300 font-semibold"
            >
              <Send className="w-3.5 h-3.5" /> Send Test Email
            </button>
          </div>

          <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold text-white">
                <Webhook className="w-4 h-4 text-cyan-400" />
                <span>Webhook Alerts</span>
              </div>
              <input
                type="checkbox"
                checked={pref.webhook_notifications_enabled}
                onChange={(e) =>
                  setPref({ ...pref, webhook_notifications_enabled: e.target.checked })
                }
                className="accent-emerald-500 w-4 h-4"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Webhook Endpoint URL</label>
              <input
                type="url"
                value={pref.webhook_url || ''}
                onChange={(e) => setPref({ ...pref, webhook_url: e.target.value })}
                placeholder="https://hooks.slack.com/services/..."
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white"
              />
            </div>
            <button
              type="button"
              onClick={() => handleTest('WEBHOOK')}
              className="flex items-center gap-1.5 text-xs text-cyan-400 hover:text-cyan-300 font-semibold"
            >
              <Send className="w-3.5 h-3.5" /> Send Test Webhook
            </button>
          </div>
        </div>

        {/* Event Triggers & Cooldown */}
        <div className="border-t border-slate-800 pt-5 space-y-4">
          <h2 className="text-xs font-bold uppercase font-mono text-slate-300 flex items-center gap-2">
            <Bell className="w-3.5 h-3.5 text-emerald-400" />
            <span>Alert Subscriptions & Storm Protection</span>
          </h2>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs text-slate-300">
            <label className="flex items-center gap-2.5 p-3 rounded-xl bg-slate-900/50 border border-slate-800 cursor-pointer">
              <input
                type="checkbox"
                checked={pref.notify_on_down}
                onChange={(e) => setPref({ ...pref, notify_on_down: e.target.checked })}
                className="accent-emerald-500"
              />
              <span>Notify on Service Outage (DOWN)</span>
            </label>
            <label className="flex items-center gap-2.5 p-3 rounded-xl bg-slate-900/50 border border-slate-800 cursor-pointer">
              <input
                type="checkbox"
                checked={pref.notify_on_recovery}
                onChange={(e) => setPref({ ...pref, notify_on_recovery: e.target.checked })}
                className="accent-emerald-500"
              />
              <span>Notify on Automated Recovery</span>
            </label>
            <label className="flex items-center gap-2.5 p-3 rounded-xl bg-slate-900/50 border border-slate-800 cursor-pointer">
              <input
                type="checkbox"
                checked={pref.notify_on_high_latency}
                onChange={(e) => setPref({ ...pref, notify_on_high_latency: e.target.checked })}
                className="accent-emerald-500"
              />
              <span>Notify on High Latency (DEGRADED)</span>
            </label>
            <label className="flex items-center gap-2.5 p-3 rounded-xl bg-slate-900/50 border border-slate-800 cursor-pointer">
              <input
                type="checkbox"
                checked={pref.notify_on_repeated_failure}
                onChange={(e) =>
                  setPref({ ...pref, notify_on_repeated_failure: e.target.checked })
                }
                className="accent-emerald-500"
              />
              <span>Notify on Repeated Failure Milestones</span>
            </label>
          </div>

          <div className="max-w-xs">
            <label className="block text-xs font-semibold text-slate-300 mb-1">
              Alert Cooldown (seconds)
            </label>
            <input
              type="number"
              min={30}
              max={86400}
              value={pref.alert_cooldown_seconds}
              onChange={(e) =>
                setPref({ ...pref, alert_cooldown_seconds: Number(e.target.value) })
              }
              className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-bold text-xs transition disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            <span>{saving ? 'Saving...' : 'Save Notification Settings'}</span>
          </button>
        </div>
      </form>

      {/* Delivery Log */}
      <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5">
        <h2 className="text-sm font-bold text-white mb-4">Recent Notification Deliveries</h2>
        {logs.length === 0 ? (
          <p className="text-xs font-mono text-slate-400">No notifications dispatched yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="text-[10px] text-slate-400 uppercase border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-3">Timestamp</th>
                  <th className="py-2 pr-3">Channel</th>
                  <th className="py-2 pr-3">Event</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Subject</th>
                  <th className="py-2">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-900">
                {logs.map((l) => (
                  <tr key={l.id}>
                    <td className="py-2.5 pr-3 text-slate-400">
                      {new Date(l.created_at).toLocaleString()}
                    </td>
                    <td className="py-2.5 pr-3 text-slate-200">{l.channel}</td>
                    <td className="py-2.5 pr-3 text-cyan-400">{l.event_type}</td>
                    <td className="py-2.5 pr-3">
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] ${
                          l.status === 'SENT'
                            ? 'bg-emerald-950 text-emerald-400'
                            : l.status === 'FAILED'
                            ? 'bg-rose-950 text-rose-400'
                            : 'bg-amber-950 text-amber-400'
                        }`}
                      >
                        {l.status}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 font-sans text-slate-200 max-w-xs truncate">
                      {l.subject}
                    </td>
                    <td className="py-2.5 text-slate-400 max-w-xs truncate">
                      {l.error_detail || l.recipient}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
