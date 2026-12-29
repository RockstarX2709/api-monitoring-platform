import React, { useEffect, useState } from 'react';
import { KeyRound, Save, Shield, User as UserIcon } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { UserPreference } from '../types';

export const AccountSettingsPage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const { addToast } = useToast();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPw, setCurrentPw] = useState('');
  const [newPw, setNewPw] = useState('');
  const [changingPw, setChangingPw] = useState(false);

  const [pref, setPref] = useState<UserPreference | null>(null);
  const [savingPref, setSavingPref] = useState(false);

  useEffect(() => {
    api.getPreferences().then(setPref).catch(() => {});
  }, []);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await api.updateMe(fullName);
      await refreshUser();
      addToast('success', 'Profile updated');
    } catch (err: any) {
      addToast('error', 'Profile update failed', err.message);
    } finally {
      setSavingProfile(false);
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setChangingPw(true);
    try {
      await api.changePassword(currentPw, newPw);
      setCurrentPw('');
      setNewPw('');
      addToast('success', 'Password changed successfully');
    } catch (err: any) {
      addToast('error', 'Password change failed', err.message);
    } finally {
      setChangingPw(false);
    }
  };

  const handleSaveDefaults = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pref) return;
    setSavingPref(true);
    try {
      const updated = await api.updatePreferences(pref);
      setPref(updated);
      addToast('success', 'Default monitoring preferences updated');
    } catch (err: any) {
      addToast('error', 'Update failed', err.message);
    } finally {
      setSavingPref(false);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-xl font-bold text-white">Account & Workspace Settings</h1>
        <p className="text-xs text-slate-400">
          Manage your profile, security credentials, and default monitoring preferences
        </p>
      </div>

      {/* Profile */}
      <form
        onSubmit={handleSaveProfile}
        className="bg-[#0f172a] border border-slate-800 rounded-2xl p-6 space-y-4"
      >
        <div className="flex items-center gap-2 text-sm font-bold text-white">
          <UserIcon className="w-4 h-4 text-emerald-400" />
          <span>Profile Details</span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Email</label>
            <input
              type="email"
              disabled
              value={user?.email || ''}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-slate-400"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Full Name</label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-emerald-500"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={savingProfile}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-bold text-xs"
          >
            <Save className="w-3.5 h-3.5" />
            <span>{savingProfile ? 'Saving...' : 'Save Profile'}</span>
          </button>
        </div>
      </form>

      {/* Default Polling Preferences */}
      {pref && (
        <form
          onSubmit={handleSaveDefaults}
          className="bg-[#0f172a] border border-slate-800 rounded-2xl p-6 space-y-4"
        >
          <div className="flex items-center gap-2 text-sm font-bold text-white">
            <Shield className="w-4 h-4 text-cyan-400" />
            <span>Default Monitoring Preferences</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Default Interval (sec)</label>
              <input
                type="number"
                min={5}
                max={3600}
                value={pref.default_poll_interval_seconds}
                onChange={(e) =>
                  setPref({ ...pref, default_poll_interval_seconds: Number(e.target.value) })
                }
                className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Default Timeout (sec)</label>
              <input
                type="number"
                min={1}
                max={60}
                step="0.5"
                value={pref.default_timeout_seconds}
                onChange={(e) =>
                  setPref({ ...pref, default_timeout_seconds: Number(e.target.value) })
                }
                className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Timezone</label>
              <input
                type="text"
                value={pref.timezone}
                onChange={(e) => setPref({ ...pref, timezone: e.target.value })}
                className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white"
              />
            </div>
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={savingPref}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-white border border-slate-700 font-bold text-xs"
            >
              <Save className="w-3.5 h-3.5" />
              <span>{savingPref ? 'Saving...' : 'Save Preferences'}</span>
            </button>
          </div>
        </form>
      )}

      {/* Password */}
      <form
        onSubmit={handleChangePassword}
        className="bg-[#0f172a] border border-slate-800 rounded-2xl p-6 space-y-4"
      >
        <div className="flex items-center gap-2 text-sm font-bold text-white">
          <KeyRound className="w-4 h-4 text-amber-400" />
          <span>Change Password</span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Current Password</label>
            <input
              type="password"
              required
              value={currentPw}
              onChange={(e) => setCurrentPw(e.target.value)}
              className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">New Password (8+ chars)</label>
            <input
              type="password"
              required
              minLength={8}
              value={newPw}
              onChange={(e) => setNewPw(e.target.value)}
              className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={changingPw}
            className="px-4 py-2 rounded-xl bg-amber-600 hover:bg-amber-500 text-slate-950 font-bold text-xs"
          >
            {changingPw ? 'Updating...' : 'Update Password'}
          </button>
        </div>
      </form>
    </div>
  );
};
