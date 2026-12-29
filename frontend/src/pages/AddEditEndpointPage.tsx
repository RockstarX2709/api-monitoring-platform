import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Plus, Save, ShieldCheck, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';

interface AddEditEndpointPageProps {
  onSaved: () => Promise<void>;
}

export const AddEditEndpointPage: React.FC<AddEditEndpointPageProps> = ({ onSaved }) => {
  const { id } = useParams();
  const isEdit = Boolean(id);
  const navigate = useNavigate();
  const { addToast } = useToast();

  const [loading, setLoading] = useState(isEdit);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [name, setName] = useState('');
  const [url, setUrl] = useState('');
  const [httpMethod, setHttpMethod] = useState('GET');
  const [expectedStatus, setExpectedStatus] = useState(200);
  const [interval, setInterval] = useState(60);
  const [timeout, setTimeoutVal] = useState(10);
  const [degradedMs, setDegradedMs] = useState(1000);
  const [headers, setHeaders] = useState<{ key: string; value: string }[]>([]);
  const [requestBody, setRequestBody] = useState('');

  // Reliability policy
  const [failureThreshold, setFailureThreshold] = useState(2);
  const [recoveryThreshold, setRecoveryThreshold] = useState(1);
  const [maxRetries, setMaxRetries] = useState(2);
  const [cbThreshold, setCbThreshold] = useState(5);
  const [cbCooldown, setCbCooldown] = useState(120);
  const [alertCooldown, setAlertCooldown] = useState(300);
  const [verifySsl, setVerifySsl] = useState(true);
  const [followRedirects, setFollowRedirects] = useState(true);

  useEffect(() => {
    if (!id) return;
    const load = async () => {
      try {
        const detail = await api.getEndpointDetail(id, 24);
        const ep = detail.endpoint;
        setName(ep.name);
        setUrl(ep.url);
        setHttpMethod(ep.http_method);
        setExpectedStatus(ep.expected_status_code);
        setInterval(ep.check_interval_seconds);
        setTimeoutVal(ep.timeout_seconds);
        setDegradedMs(ep.degraded_threshold_ms);
        if (ep.request_headers) {
          setHeaders(Object.entries(ep.request_headers).map(([key, value]) => ({ key, value })));
        }
        if (ep.config) {
          setFailureThreshold(ep.config.failure_threshold);
          setRecoveryThreshold(ep.config.recovery_threshold);
          setMaxRetries(ep.config.max_retries);
          setCbThreshold(ep.config.circuit_breaker_threshold);
          setCbCooldown(ep.config.circuit_breaker_cooldown_seconds);
          setAlertCooldown(ep.config.alert_cooldown_seconds);
          setVerifySsl(ep.config.verify_ssl);
          setFollowRedirects(ep.config.follow_redirects);
        }
      } catch (err: any) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [id]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);

    const reqHeaders: Record<string, string> = {};
    for (const h of headers) {
      if (h.key.trim()) reqHeaders[h.key.trim()] = h.value;
    }

    const payload = {
      name: name.trim(),
      url: url.trim(),
      http_method: httpMethod,
      expected_status_code: Number(expectedStatus),
      check_interval_seconds: Number(interval),
      timeout_seconds: Number(timeout),
      degraded_threshold_ms: Number(degradedMs),
      request_headers: Object.keys(reqHeaders).length ? reqHeaders : undefined,
      request_body: ['POST', 'PUT', 'PATCH'].includes(httpMethod) && requestBody ? requestBody : undefined,
      config: {
        failure_threshold: Number(failureThreshold),
        recovery_threshold: Number(recoveryThreshold),
        max_retries: Number(maxRetries),
        circuit_breaker_threshold: Number(cbThreshold),
        circuit_breaker_cooldown_seconds: Number(cbCooldown),
        alert_cooldown_seconds: Number(alertCooldown),
        verify_ssl: verifySsl,
        follow_redirects: followRedirects,
      },
    };

    try {
      if (isEdit && id) {
        await api.updateEndpoint(id, payload);
        addToast('success', 'Monitor updated', `${payload.name} configuration saved.`);
        await onSaved();
        navigate(`/endpoints/${id}`);
      } else {
        const created = await api.createEndpoint(payload);
        addToast('success', 'Monitor created', `Started polling ${created.name}.`);
        await onSaved();
        navigate(`/endpoints/${created.id}`);
      }
    } catch (err: any) {
      setError(err.message || 'Failed to save endpoint');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="max-w-3xl mx-auto bg-[#0f172a] border border-slate-800 rounded-2xl p-8 animate-pulse text-xs font-mono text-slate-400">
        Loading monitor configuration...
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <button
        onClick={() => navigate(-1)}
        className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-white transition"
      >
        <ArrowLeft className="w-4 h-4" />
        <span>Back</span>
      </button>

      <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-6 sm:p-8 shadow-xl">
        <div className="mb-6">
          <h1 className="text-xl font-bold text-white">
            {isEdit ? 'Edit API Monitor' : 'Add New API Monitor'}
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Configure target URL, polling cadence, retry backoff, and circuit-breaker thresholds
          </p>
        </div>

        {error && (
          <div className="mb-5 p-3 rounded-xl bg-rose-950/60 border border-rose-800 text-rose-300 text-xs">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">Service Name</label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Checkout Payment API"
                className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm text-white focus:outline-none focus:border-emerald-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">HTTP Method</label>
              <select
                value={httpMethod}
                onChange={(e) => setHttpMethod(e.target.value)}
                className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm font-mono text-white focus:outline-none focus:border-emerald-500"
              >
                {['GET', 'POST', 'HEAD', 'PUT', 'PATCH', 'DELETE'].map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">Target URL</label>
            <input
              type="url"
              required
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://api.example.com/v1/health"
              className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs font-mono text-white focus:outline-none focus:border-emerald-500"
            />
            <p className="text-[11px] text-slate-500 mt-1 flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
              Protected by SSRF validation (public HTTP/HTTPS targets only)
            </p>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">Expected Status</label>
              <input
                type="number"
                min={100}
                max={599}
                required
                value={expectedStatus}
                onChange={(e) => setExpectedStatus(Number(e.target.value))}
                className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-emerald-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">Interval (sec)</label>
              <input
                type="number"
                min={5}
                max={3600}
                required
                value={interval}
                onChange={(e) => setInterval(Number(e.target.value))}
                className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-emerald-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">Timeout (sec)</label>
              <input
                type="number"
                min={1}
                max={60}
                step="0.5"
                required
                value={timeout}
                onChange={(e) => setTimeoutVal(Number(e.target.value))}
                className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-emerald-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">Degraded (ms)</label>
              <input
                type="number"
                min={50}
                max={30000}
                required
                value={degradedMs}
                onChange={(e) => setDegradedMs(Number(e.target.value))}
                className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-emerald-500"
              />
            </div>
          </div>

          {/* Custom Headers */}
          <div className="border-t border-slate-800 pt-5">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold text-slate-200">Custom Request Headers</span>
              <button
                type="button"
                onClick={() => setHeaders((prev) => [...prev, { key: '', value: '' }])}
                className="text-xs text-emerald-400 hover:text-emerald-300 flex items-center gap-1 font-semibold"
              >
                <Plus className="w-3.5 h-3.5" /> Add Header
              </button>
            </div>
            <div className="space-y-2">
              {headers.map((h, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <input
                    type="text"
                    placeholder="Header-Name"
                    value={h.key}
                    onChange={(e) => {
                      const next = [...headers];
                      next[idx].key = e.target.value;
                      setHeaders(next);
                    }}
                    className="flex-1 bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white"
                  />
                  <input
                    type="text"
                    placeholder="Value"
                    value={h.value}
                    onChange={(e) => {
                      const next = [...headers];
                      next[idx].value = e.target.value;
                      setHeaders(next);
                    }}
                    className="flex-1 bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white"
                  />
                  <button
                    type="button"
                    onClick={() => setHeaders((prev) => prev.filter((_, i) => i !== idx))}
                    className="p-2 rounded-xl bg-slate-800 hover:bg-rose-950 text-slate-400 hover:text-rose-400"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          {['POST', 'PUT', 'PATCH'].includes(httpMethod) && (
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">Request Body (JSON / Text)</label>
              <textarea
                rows={3}
                value={requestBody}
                onChange={(e) => setRequestBody(e.target.value)}
                placeholder='{"ping": true}'
                className="w-full bg-slate-900 border border-slate-800 rounded-xl p-3 text-xs font-mono text-white focus:outline-none focus:border-emerald-500"
              />
            </div>
          )}

          {/* Reliability Engineering Policy */}
          <div className="border-t border-slate-800 pt-5 space-y-4">
            <h2 className="text-xs font-bold uppercase font-mono text-slate-300">
              Reliability & Circuit Breaker Policy
            </h2>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Failure Threshold</label>
                <input
                  type="number"
                  min={1}
                  max={20}
                  value={failureThreshold}
                  onChange={(e) => setFailureThreshold(Number(e.target.value))}
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Recovery Threshold</label>
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={recoveryThreshold}
                  onChange={(e) => setRecoveryThreshold(Number(e.target.value))}
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Transient Retries</label>
                <input
                  type="number"
                  min={0}
                  max={5}
                  value={maxRetries}
                  onChange={(e) => setMaxRetries(Number(e.target.value))}
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">CB Trip Failures</label>
                <input
                  type="number"
                  min={2}
                  max={50}
                  value={cbThreshold}
                  onChange={(e) => setCbThreshold(Number(e.target.value))}
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">CB Cooldown (sec)</label>
                <input
                  type="number"
                  min={10}
                  max={3600}
                  value={cbCooldown}
                  onChange={(e) => setCbCooldown(Number(e.target.value))}
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Alert Cooldown (sec)</label>
                <input
                  type="number"
                  min={30}
                  max={86400}
                  value={alertCooldown}
                  onChange={(e) => setAlertCooldown(Number(e.target.value))}
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-white"
                />
              </div>
            </div>

            <div className="flex flex-wrap gap-6 pt-1">
              <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={verifySsl}
                  onChange={(e) => setVerifySsl(e.target.checked)}
                  className="accent-emerald-500"
                />
                <span>Verify TLS Certificates</span>
              </label>
              <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={followRedirects}
                  onChange={(e) => setFollowRedirects(e.target.checked)}
                  className="accent-emerald-500"
                />
                <span>Follow Safe Redirects</span>
              </label>
            </div>
          </div>

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={() => navigate(-1)}
              className="px-4 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-bold text-xs transition disabled:opacity-50"
            >
              <Save className="w-4 h-4" />
              <span>{submitting ? 'Saving...' : isEdit ? 'Save Changes' : 'Create Monitor'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
